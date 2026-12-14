from urllib.parse import urlparse
from workers import WorkerEntrypoint, Response
#from pyodide.ffi import to_py as py

def py(x):
    return x.to_py() if hasattr(x, "to_py") else x

H = {"Access-Control-Allow-Origin": "*",
     "Access-Control-Allow-Headers": "Content-Type",
     "Access-Control-Allow-Methods": "POST, OPTIONS"}
COLS = {"projects": ["id", "name", "del", "u"],
        "entries": ["id", "pid", "task", "s", "e", "del", "u"],
        "events": ["id", "title", "d", "k", "done", "del", "u"]}


def enc(c, v):
    # None در پایتون برای D1 «undefined» می‌شود و رد می‌شود؛ تنها ستونِ nullable «e» است
    return v if v is not None else (-1 if c == "e" else "")


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            return await self.handle(request)
        except Exception as ex:  # خطا هم با هدر CORS برمی‌گردد تا مرورگر متن واقعی را نشان دهد
            return Response.json({"error": f"{type(ex).__name__}: {ex}"}, status=500, headers=H)

    async def handle(self, request):
        if request.method == "OPTIONS":
            return Response("", headers=H)
        if request.method != "POST" or urlparse(request.url).path != "/api/sync":
            return Response("not found", status=404, headers=H)

        b = py(await request.json())
        user = str(b.get("user") or "").strip().lower()[:40]
        if not user:
            return Response.json({"error": "user required"}, status=400, headers=H)

        db, since = self.env.DB, b.get("since") or {}
        res = {"cur": {}, "more": False}

        for t, cols in COLS.items():
            marks = ",".join(["?"] * (len(cols) + 1))
            nxt = f"(SELECT COALESCE(MAX(srv),0)+1 FROM {t})"  # شماره‌ی ترتیب commit
            upd = ",".join(f"{c}=excluded.{c}" for c in cols[1:])
            sql = (f"INSERT INTO {t}(user,{','.join(cols)},srv) VALUES({marks},{nxt}) "
                   f"ON CONFLICT(id) DO UPDATE SET {upd},srv=excluded.srv "
                   f"WHERE excluded.u > {t}.u AND {t}.user = excluded.user")
            for r in (b.get(t) or [])[:15]:
                await db.prepare(sql).bind(user, *[enc(c, r.get(c)) for c in cols]).run()

            cur = int(since.get(t) or 0)
            q = f"SELECT {','.join(cols)},srv FROM {t} WHERE user=? AND srv>? ORDER BY srv LIMIT 500"
            rows = py((await db.prepare(q).bind(user, cur).all()).results)
            for x in rows:
                if t == "entries" and x["e"] == -1:
                    x["e"] = None
            res[t] = rows
            res["cur"][t] = max([cur] + [x["srv"] for x in rows])
            res["more"] = res["more"] or len(rows) == 500

        return Response.json(res, headers=H)