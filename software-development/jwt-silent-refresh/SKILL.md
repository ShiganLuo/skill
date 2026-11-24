---
name: jwt-silent-refresh
description: Use when debugging 401 silent-refresh or dead-button hangs.
tags: [jwt, axios, auth, spring-boot, vue]
---

# JWT Silent-Refresh & 401-Retry State Machine

## When to Use

- User reports 页面放一段时间后按钮全失灵 / 需要手动刷新 / 莫名掉登录, or any 无感刷新 / token-refresh work in Vue+axios frontends.
- Building or reviewing axios interceptors with `isRefreshing` + request-queue replay, Pinia token persistence, or JWT dual-token (access+refresh) flows.
- Verifying whether a deployed frontend actually contains a committed auth fix.

Cross-stack pattern: Spring Boot JWT dual-token (short access + long refresh) + axios interceptors doing silent refresh and request replay. Used in the user's blog (拾感日记) and bioplatform projects. Overlaps with the user-owned `spring-security-jwt` skill (which covers backend filter/entry-point); this one is the **frontend state-machine half** plus the end-to-end debugging recipe.

## The Golden Symptom

> 页面放着不操作一段时间后所有按钮失灵——不报错、不退出、不刷新——F5 手动刷新后一切恢复。

This is almost always the interceptor's module-level state (`isRefreshing`, pending `requests`, `refreshFailed`) getting stuck — F5 resets module vars, which is why refresh "fixes" it. Access token TTL (commonly 1h) is the "long idle" trigger.

## Invariants (violating ANY one → dead buttons)

1. **`isRefreshing = false` in `finally`, never only in `catch`.** The success path `return axiosInstance(originalRequest)` exits from inside `try`; catch-only reset leaves the flag stuck `true` after the FIRST successful silent refresh. Thereafter every 401 takes the "queue behind leader" branch and pends forever (leader will never come).
2. **Refresh failure must flush the queue first**: `requests.forEach(cb => cb(null)); requests = []` before `logOut()`. Otherwise requests queued during the refresh `await` hang permanently.
3. **Guard empty result**: `const t = res.data.result; if (!t) throw new Error('refreshToken 返回空')`. Null result otherwise flows into `setToken(undefined)` and corrupts store + localStorage persistence.
4. **No refreshToken → don't enter the refresh machinery.** Treat business-401 as a normal error (respect `config.silent`). Otherwise every anonymous 401 fires a doomed refresh (`{refreshToken:''}` → 400) then spurious `logOut()` + toasts.

## Token Persistence Hydration

The Pinia store must restore `accessToken`/`refreshToken` from localStorage at init, the same way it restores `userInfo`. If only `userInfo` is hydrated: UI shows "logged in", requests go out unauthenticated, and the next 401 refreshes with an EMPTY refreshToken → guaranteed failure → `logOut()` wipes the login state. Symptom: "登录状态丢了 / 莫名掉登录". Storage format must round-trip through the same helper (`_setLocalItem`/`_getLocalItem`, Base64+JSON).

## Other Traps

- **Calls that always 401 for anonymous users** (e.g. visit-counter `addView` with no userId → backend "请先登录") ignite the whole refresh machinery on every page load. Verified live: a `/admin/users/refreshToken` request in the network log of a fresh anonymous load. Guard client-side (skip when anonymous) or make the endpoint return 200-no-op.
- **Non-token 401 retry loop**: a business-401 that is NOT about expiry (permission denied, "请先登录" from empty SecurityContext) retried after refresh 401s again → refresh again → caller's promise NEVER settles (invisible hang). Kill the class with a once-guard: `if (config._retry) return reject; config._retry = true` before the retry. Note: retrying the SAME request object re-enters the interceptor recursively — this is the loop's engine.
- **`refreshFailed` breaker latch**: a latched breaker blocks refresh until page reload and its reject is SILENT (`Promise.reject(new Error('登录已失效'))`, no toast) — buttons look dead. If you latch, every setter must also visibly end the session (logOut + redirect), and remember `logOut()` implemented with `setTimeout(...,300)` races concurrent requests.
- **el-upload `:action` bypasses axios entirely** — no interceptor refresh/retry at all; expired token = upload dies with no recovery. Pass `:headers="{ Authorization: \`Bearer ${accessToken}\` }"` explicitly and know it won't auto-heal.

## Debugging Recipe: deployed code ≠ source

Never trust "the fix is committed". Verify the DEPLOYED bundle shape:

```bash
# find the chunk carrying the refresh chain
docker exec <container> sh -c "grep -l '登录状态已过期' /usr/share/nginx/**/html/assets/*.js"
# pull it and inspect the ~1KB window around that string (python re, print ±700 chars)
```

Look for: `try{...}catch{...}finally{X=!1}` (fixed) vs catch-only reset (broken); request interceptor containing `X&&(X=!1)` (broken, unconditional breaker reset); queue flush `forEach(...(null))` inside catch (fixed). Also compare image `CreatedAt` vs the fix commit time — an image built hours BEFORE the fix commit means it never shipped. See `references/bundle-shape-diagnostics.md` for real pre/post-fix minified excerpts.

## Background

Why HTTP 200 + business code 401 (not HTTP 401): axios `validateStatus` routes non-2xx to the error handler where refresh logic is easy to omit; keeping 200 lands 401s in the success handler where the refresh flow lives. If ANY layer can emit HTTP 401 (nginx, Spring default entry point), the error handler needs the same refresh path. Details: user-owned skill `spring-security-jwt`.
