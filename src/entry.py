from urllib.parse import urlparse
from workers import WorkerEntrypoint, Response
from js import null

H = {"Access-Control-Allow-Origin": "*",
     "Access-Control-Allow-Headers": "Content-Type",
     "Access-Control-Allow-Methods": "POST, OPTIONS"}
COLS = {"projects": ["id", "name", "del", "u"],
        "entries": ["id", "pid", "task", "s", "e", "del", "u"],
        "events": ["id", "title", "d", "k", "done", "del", "u"]}


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        if request.method == "OPTIONS":
            return Response("", headers=H)
        if request.method != "POST" or urlparse(request.url).path != "/api/sync":
            return Response("not found", status=404, headers=H)

        b = (await request.json()).to_py()
        user = str(b.get("user") or "").strip().lower()[:40]
        if not user:
            return Response.json({"error": "user required"}, status=400, headers=H)

        db, since = self.env.DB, b.get("since") or {}
        res = {"cur": {}, "more": False}

        for t, cols in COLS.items():
            # 1) push: idempotent upsert, last-write-wins by client timestamp `u`
            marks = ",".join(["?"] * (len(cols) + 1))
            nxt = f"(SELECT COALESCE(MAX(srv),0)+1 FROM {t})"  # sequence = commit order
            upd = ",".join(f"{c}=excluded.{c}" for c in cols[1:])
            sql = (f"INSERT INTO {t}(user,{','.join(cols)},srv) VALUES({marks},{nxt}) "
                   f"ON CONFLICT(id) DO UPDATE SET {upd},srv=excluded.srv "
                   f"WHERE excluded.u > {t}.u AND {t}.user = excluded.user")
            for r in (b.get(t) or [])[:15]:
                vals = [null if r.get(c) is None else r.get(c) for c in cols]
                await db.prepare(sql).bind(user, *vals).run()

            # 2) pull: everything written (by anyone) since this client's cursor
            cur = int(since.get(t) or 0)
            q = f"SELECT {','.join(cols)},srv FROM {t} WHERE user=? AND srv>? ORDER BY srv LIMIT 500"
            rows = (await db.prepare(q).bind(user, cur).all()).results.to_py()
            res[t] = rows
            res["cur"][t] = max([cur] + [x["srv"] for x in rows])
            res["more"] = res["more"] or len(rows) == 500

        return Response.json(res, headers=H)
