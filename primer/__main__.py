import argparse
import functools
import http.server
import json
import os
import sys
from pathlib import Path

from .demo import demo
from .config import load_env
from .evaluate import evaluate, injection_check
from .llm import OpenAIClient
from .network import notify
from .pipeline import locked, run
from .render import render
from .store import Store, now, write_json


def parser():
    result = argparse.ArgumentParser(description="Evidence-first investor primer. Demo data is explicitly synthetic.")
    result.add_argument("--data", default=str(Path(__file__).resolve().parent.parent / "data"), help="Data directory")
    commands = result.add_subparsers(dest="command", required=True)
    for command in ("run", "demo", "render", "status", "audit", "human-packet", "disagreement-packet"):
        sub = commands.add_parser(command)
        sub.add_argument("--company", default="Microsoft")
        if command == "run":
            sub.add_argument("--limit", type=int, default=10)
            sub.add_argument("--reuse-evidence", action="store_true", help="Rebuild from stored claims without discovery or fetching")
            sub.add_argument("--deep", action="store_true", help="Question-specific discovery and diverse model-selected reading list")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8000)
    panel = commands.add_parser('panel')
    panel.add_argument('--port',type=int,default=8002)
    panel.add_argument('--state',default=str(Path(__file__).resolve().parents[1]/'panel-state'))
    panel.add_argument('--open',action='store_true',help='Open the private session in your default browser')
    commands.add_parser("restore-check")
    toggle = commands.add_parser("source")
    toggle.add_argument("action", choices=("disable", "enable"))
    toggle.add_argument("id", type=int)
    evaluate_parser = commands.add_parser("evaluate")
    evaluate_parser.add_argument("--cases", required=True)
    commands.add_parser("injection-check")
    commands.add_parser("alert-test")
    commands.add_parser("costs")
    score = commands.add_parser("score-human")
    score.add_argument("--packet", required=True)
    disagreement_score = commands.add_parser("score-disagreement")
    disagreement_score.add_argument("--packet", required=True)
    research_parser = commands.add_parser("research")
    research_parser.add_argument("--company", default="Microsoft")
    research_parser.add_argument("--focus", required=True)
    research_parser.add_argument("--limit", type=int, default=8)
    return result


class PublicHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?", 1)[0].rstrip("/") in ("", "/index.html"):
            self.path = "/index.html"
        super().do_GET()

    def end_headers(self):
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main(argv=None):
    args = parser().parse_args(argv)
    root = Path(args.data).expanduser().resolve()
    try:
        load_env()
        if args.command == "run":
            result = run(args.company, root, args.limit, reuse_evidence=args.reuse_evidence, deep=args.deep)
        elif args.command == "research":
            from .research import research
            result = research(root, args.company, args.focus, args.limit)
        elif args.command == "demo":
            result = demo(args.company, root)
        elif args.command == "serve":
            public = root / "public"
            if not (public / "index.html").exists():
                raise ValueError("No rendered primer. Run demo, run, or render first.")
            handler = functools.partial(PublicHandler, directory=str(public))
            server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
            print("Serving public reports only at http://127.0.0.1:" + str(args.port), flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return 0
        elif args.command == 'panel':
            from .panel import serve as serve_panel
            serve_panel(args.state,root,args.port,args.open)
            return 0
        elif args.command == "evaluate":
            result = evaluate(Path(args.cases).expanduser().resolve(), root / "evaluation.json")
        elif args.command in ("audit", "human-packet", "score-human", "disagreement-packet", "score-disagreement"):
            from .verification import audit, human_packet, score_human_packet, disagreement_packet, score_disagreement
            with locked(root):
                if args.command == "audit":
                    result = audit(root, args.company)
                elif args.command == "human-packet":
                    result = human_packet(root, args.company)
                elif args.command == "disagreement-packet":
                    result = disagreement_packet(root,args.company)
                elif args.command == "score-disagreement":
                    result = score_disagreement(root,args.packet)
                else:
                    result = score_human_packet(root, args.packet)
        elif args.command == "injection-check":
            with locked(root):
                result = injection_check(OpenAIClient(root))
                write_json(root / "injection-check.json", result)
        elif args.command == "alert-test":
            if not os.environ.get("ALERT_WEBHOOK_URL"):
                raise ValueError("Set ALERT_WEBHOOK_URL first")
            result = {"delivered": notify(os.environ["ALERT_WEBHOOK_URL"], "Investor primer test alert — " + now())}
        elif args.command == "costs":
            from .budget import Budget
            trace = root / "api-events.jsonl"
            events = [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
            estimates = [e.get("estimated_usd") for e in events]
            result = {"api_attempts": len(events), "input_tokens": sum(e.get("usage", {}).get("input_tokens", 0) for e in events),
                      "output_tokens": sum(e.get("usage", {}).get("output_tokens", 0) for e in events),
                      "search_calls": sum(e.get("search_calls", 0) for e in events),
                      "estimated_usd": sum(estimates) if all(e is not None for e in estimates) else None,
                      "note": "Estimates only. Missing rates or failed responses mean costs may be unknown. Check provider billing."}
            result["budget_guard"] = Budget(root).summary()
            if all(e is not None for e in estimates):
                result["estimated_usd"] = result["budget_guard"]["estimated_usd"]
        else:
            with locked(root):
                store = Store(root)
                try:
                    if args.command == "restore-check":
                        result = store.verify_restore()
                    elif args.command == "render":
                        result = {"html": str(render(store, args.company))}
                    elif args.command == "status":
                        result = {"sources": store.sources(args.company),
                                  "runs": store.rows("SELECT * FROM runs WHERE company=? ORDER BY id DESC LIMIT 10", (args.company,)),
                                  "has_primer": store.latest(args.company) is not None}
                    elif args.command == "source":
                        rows = store.rows("SELECT * FROM sources WHERE id=?", (args.id,))
                        if not rows:
                            raise ValueError("Unknown source ID")
                        store.execute("UPDATE sources SET disabled=? WHERE id=?", (int(args.action == "disable"), args.id))
                        render(store, rows[0]["company"])
                        store.backup()
                        result = {"source_id": args.id, "disabled": args.action == "disable"}
                finally:
                    store.close()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result.get("passed") is False or result.get("status") == "degraded" or result.get("failures"):
            return 1
        if args.command == 'audit' and (result.get('mechanical_failures') or not result.get('publication',{}).get('validated')):
            return 1
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())