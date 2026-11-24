# Bundle-Shape Diagnostics — Real Pre/Post-Fix Minified Excerpts

Case study: 拾感日记 blog, 2026-11-16. Commit 4a0578e (2026-10-23 14:03) fixed the admin interceptor; the deployed admin image was built 11:06 the SAME day (before the fix). The symptom persisted live for weeks ("按钮全失灵必须F5") because nobody checked the deployed bundle.

## Where the refresh chain lives in built bundles

- Admin (blog-vue3-back): `/usr/share/nginx/back/html/assets/index-*.js` (Vite chunk containing string `登录状态已过期`)
- Front (blog-vue3-front): `/usr/share/nginx/front/html/assets/js/index-*.js`

Extract: `docker exec <container> sh -c "grep -l '登录状态已过期' <assets dir>/*.js"` → `cat` the file → python: find the string, print ±700 chars around it.

## BROKEN (pre-fix) — actual minified excerpt from the live admin bundle

```js
// request interceptor — unconditional breaker reset (bug #2):
e&&(x1&&(x1=!1),t.headers.set({Authorization:*** ${e}`})),...
// (x1=refreshFailed, d1=isRefreshing)

// response interceptor — catch-only reset, NO finally (bug #1):
d1=!0;try{const s=(yield a1.post("/admin/users/refreshToken",{refreshToken:i.refreshToken})).data.result;
if(!s)throw new Error("refreshToken 返回空");return i.setToken(s),Dt.forEach(d=>d(s)),Dt=[],
r.headers.set("Authorization",`Bearer ${s}`),a1(r)}
catch(o){return x1=!0,d1=!1,Dt.forEach(s=>s(null)),Dt=[],i.logOut(),
_t.warning("登录状态已过期，请重新登录"),Promise.reject(o)}
```

Diagnostic tells:
- `d1=!1` sits INSIDE `catch` and there is no `finally` → success path never resets → stuck `true` after first successful silent refresh.
- `x1&&(x1=!1)` in the request interceptor → failed-refresh latch can be silently washed during `logOut()`'s 300ms async window → repeated doomed refreshes.

## FIXED (post-fix) — actual minified excerpt (deployed front bundle, which was rebuilt after the change)

```js
be=!0;try{const a=(await ie.post("/admin/users/refreshToken",{refreshToken:s.refreshToken})).data.result;
return s.setToken(a),pe.forEach(c=>c(a)),pe=[],r.headers.set("Authorization",`Bearer ${a}`),ie(r)}
catch(i){return s.logOut(),F.warning("登录状态已过期，请重新登录"),Promise.reject(i)}
finally{be=!1}
```

Note this front build STILL lacked the queue flush in `catch` (pe never gets cb(null)) and the `if(!a)throw` guard — the finally alone was not the full invariant set. Fixed in source 2026-11-16.

## Time-stamp cross-check

`docker images --format "{{.Repository}}:{{.CreatedAt}}"` on the SERVING host (not the old host — check which machine actually serves via frp/tunnel!) vs `git log --format="%ci %h %s" -1 <fix-commit>`. Image older than commit ⇒ fix not shipped. Also `ls -la` inside the container's assets dir shows the build time of the shipped files (e.g. `Oct 23 03:06` UTC = 11:06 +0800).
