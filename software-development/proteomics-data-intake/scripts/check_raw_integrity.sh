#!/usr/bin/env bash
# check_raw_integrity.sh — 快速校验 Thermo .raw 文件是否损坏
#
# 用法:
#   check_raw_integrity.sh [选项] <文件或目录...>
#
# 选项:
#   -n        只做秒级快检(尾部结构+可读性), 跳过解析校验
#   -m FILE   用 md5 清单核对 (md5sum -c 格式), 只校验清单里列出的文件
#   -s SIF    指定 openms.sif 容器 (默认 /data/16T/Database/env/openms/openms.sif)
#   -b DIR    apptainer bind 路径 (默认 /data/16T)
#
# 两级校验:
#   1) 快检(<1s/文件): 文件尾部结构。正常 Thermo RAW 以补零的页脚结尾,
#      若最后 64 字节大半非零, 说明文件在数据区被截断 -> SUSPECT
#   2) 解析(~5s/文件, 权威): ThermoRawFileParser 元数据模式只读解析,
#      不写 mzML, 读不出 = FAIL
set -u

SIF="${SIF:-/data/16T/Database/env/openms/openms.sif}"
BIND="${BIND:-/data/16T}"
PARSE=1
MANIFEST=""

while getopts "nms:b:h" opt; do
  case "$opt" in
    n) PARSE=0 ;;
    m) MANIFEST="$OPTARG" ;;
    s) SIF="$OPTARG" ;;
    b) BIND="$OPTARG" ;;
    h) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) exit 2 ;;
  esac
done
shift $((OPTIND - 1))

[ $# -gt 0 ] || { echo "用法: $0 [-n] [-m md5清单] <文件或目录...>" >&2; exit 2; }

# 展开参数为 .raw 文件列表
files=()
for arg in "$@"; do
  if [ -d "$arg" ]; then
    while IFS= read -r f; do files+=("$f"); done \
      < <(find "$arg" -maxdepth 1 -type f \( -iname '*.raw' \) | sort)
  elif [ -f "$arg" ]; then
    files+=("$arg")
  else
    echo "跳过(不存在): $arg" >&2
  fi
done
[ ${#files[@]} -gt 0 ] || { echo "没有找到 .raw 文件" >&2; exit 2; }

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

printf "%-8s %-12s %-8s %-6s %s\n" "状态" "大小(MB)" "尾部" "解析" "文件"
fail=0; suspect=0

for f in "${files[@]}"; do
  name=$(basename "$f")
  size_b=$(stat -c%s "$f")
  size_mb=$((size_b / 1024 / 1024))

  # ---- 级别1: 尾部结构快检 ----
  nz=$(tail -c 64 "$f" | tr -d '\000' | wc -c)   # 最后64字节里的非零字节数
  if [ "$nz" -gt 16 ]; then tail_st="SUSPECT"; else tail_st="OK"; fi

  # ---- 级别2: 解析校验 (元数据模式, 不写 mzML) ----
  parse_st="-"
  if [ "$PARSE" -eq 1 ]; then
    apptainer exec --bind "$BIND" "$SIF" \
      ThermoRawFileParser -i "$f" -m 1 -c "$tmp/meta.txt" -o "$tmp" \
      > "$tmp/out.log" 2>&1
    rc=$?
    if [ $rc -ne 0 ] || grep -q "ERROR" "$tmp/out.log"; then
      parse_st="FAIL"
    else
      parse_st="OK"
    fi
  fi

  # ---- 综合判定 ----
  if [ "$parse_st" = "FAIL" ]; then
    verdict="FAIL"; fail=$((fail+1))
  elif [ "$tail_st" = "SUSPECT" ]; then
    verdict="SUSPECT"; suspect=$((suspect+1))
  else
    verdict="OK"
  fi

  printf "%-8s %-12s %-8s %-6s %s\n" "$verdict" "$size_mb" "$tail_st" "$parse_st" "$name"
done

# ---- 可选: md5 清单核对 ----
if [ -n "$MANIFEST" ]; then
  echo
  echo "== MD5 核对 ($MANIFEST) =="
  (cd "$(dirname "${files[0]}")" && md5sum -c "$MANIFEST" 2>&1 | grep -v ': OK$' || true)
fi

echo
echo "共 ${#files[@]} 个文件: FAIL=$fail  SUSPECT=$suspect"
[ "$fail" -eq 0 ] && [ "$suspect" -eq 0 ] || exit 1
