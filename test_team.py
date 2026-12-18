import json, tempfile, shutil, unittest, threading
from pathlib import Path
from types import SimpleNamespace
import team as t
import inbox
from unittest.mock import patch

class Pipeline(unittest.TestCase):
    def setUp(self):
        old=t.ROOT,t.LOCAL
        self.addCleanup(lambda: vars(t).update(ROOT=old[0],LOCAL=old[1]))
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        t.ROOT=Path(folder.name).resolve()/"noten"
        t.LOCAL=t.ROOT/".local"
        t.ROOT.mkdir()
        for n in [".gitattributes",".gitignore","budget.json","memory/rules.json"]:
            (t.ROOT/n).parent.mkdir(exist_ok=True)
            shutil.copy(old[0]/n,t.ROOT/n)
        t.git("init","-b","main")
        t.git("config","user.name","Test")
        t.git("config","user.email","test@localhost")
        t.git("add",".")
        t.git("commit","-m","Test")
        t.setup()
        for role in t.ROLES:
            self.assertEqual(t.tree(role).parent, t.ROOT/"team")
        self.assertEqual(t.git("status","--porcelain"),"")
        self.c=t.db()
        self.addCleanup(self.c.close)

    def add(self,r,after=None):
        return t.add(self.c,SimpleNamespace(role=r,goal="Test",read=[],after=after or [],
                     out=[t.AREAS[r][0]+"/probe.md"]))

    def test_desktop(self):
        (t.LOCAL/"desktop").touch()
        i=self.add("dev")
        t.worker(i)
        j=t.job(self.c,i)
        self.assertEqual(j["state"],"Desktop")
        box=t.tree("dev")/".local"
        self.assertIn(j["note"],(box/f"auftrag-{i}.md").read_text(encoding="utf8"))
        with self.assertRaises(ValueError): t.collect(self.c)
        for _ in range(t.LANES-1): t.worker(self.add("dev"))
        with self.assertRaises(ValueError): t.worker(self.add("dev"))
        (box/j["note"]).write_text(json.dumps({"apps/api/probe.md":"ok"}))
        t.collect(self.c)
        self.assertFalse((box/f"auftrag-{i}.md").exists())
        t.accept(self.c,i)
        self.assertEqual((t.ROOT/"apps/api/probe.md").read_text().strip(),"ok")
        self.assertEqual(t.remaining(self.c,"dev"),[a-t.LANES for a in json.loads((t.ROOT/"budget.json").read_text())["dev"]])

    def test_background_exchange(self):
        (t.LOCAL/"desktop").touch()
        box=t.tree("dev")/".local"
        i=self.add("dev")
        with t.concurrent.futures.ThreadPoolExecutor(2) as pool:
            waiting=pool.submit(inbox.listen,box)
            t.worker(i)
            waiting.result(timeout=6)
            target=inbox.pending(box)
            self.assertEqual(target,[(f"auftrag-{i}.md",t.job(self.c,i)["note"])])
            self.assertEqual(json.loads((box/"status.json").read_text())["zustand"],"empfangen")
            path=box/target[0][1]
            path.write_text("{")
            t.await_desktop(.06,.01)
            self.assertEqual(t.job(self.c,i)["state"],"Desktop")
            path.write_text(json.dumps({"apps/api/probe.md":"Automatisch"}))
            self.assertEqual(inbox.pending(box),[])
            t.await_desktop(3,.01)
        self.assertEqual(t.job(self.c,i)["state"],"Prüfung")
        self.assertEqual(inbox.pending(box),[])
        self.assertFalse((t.ROOT/"apps/api/probe.md").exists())

    def test_dev_status(self):
        (t.LOCAL/"desktop").touch()
        box=t.tree("dev")/".local"
        box.mkdir(exist_ok=True)
        now=t.time.time()
        self.assertIn("nie gemeldet",t.dev_state(now))
        inbox.mark(box,"arbeitet",[11,12])
        self.assertIn("beschäftigt",t.dev_state())
        self.assertIn("Auftrag 11, 12",t.dev_state())
        self.assertIn("KEIN LEBENSZEICHEN",t.dev_state(now+32*60))
        inbox.mark(box,"fertig")
        self.assertIn("fertig",t.dev_state())
        inbox.mark(box,"empfangen",[13])
        self.assertIn("Arbeit nicht bestätigt",t.dev_state(now+7*60))
        (box/"inbox.ready").touch()
        self.assertIn("wartet",t.dev_state())

    def test_model_selection(self):
        i=self.add("design")
        self.assertEqual(t.design_model(self.c,i),"sol")
        for choice,(name,effort) in t.MODELS.items():
            a=SimpleNamespace(role="design",model=choice,goal="Test",read=[],after=[],out=["docs/design/test.html"])
            j=t.add(self.c,a)
            self.assertEqual(t.design_model(self.c,j),choice)
            def fake(cmd,**kwargs):
                self.assertEqual(cmd[cmd.index("-m")+1],name)
                self.assertEqual(cmd[cmd.index("-c")+1],f'model_reasoning_effort="{effort}"')
                Path(cmd[cmd.index("-o")+1]).write_text("{}")
                return SimpleNamespace(returncode=0)
            with patch.object(t,"codex_exe",return_value="codex"), patch.object(t.subprocess,"run",side_effect=fake):
                self.assertEqual(t.generate("design","test",choice),{})
            a.role="dev"
            with self.assertRaises(ValueError): t.add(self.c,a)

    def test_google_paused(self):
        (t.LOCAL/"desktop").touch()
        with self.assertRaisesRegex(ValueError,"pausiert"): self.add("qa")
        with patch("builtins.input",side_effect=["3","4","7","TEST","0"]), patch.object(t,"codex_exe",return_value="codex"), patch.object(t.subprocess,"run") as run, patch.object(t,"generate",return_value={"test.md":"OK"}) as generate:
            t.menu()
            self.assertEqual([x.args[0][0] for x in run.call_args_list],["codex"])
            self.assertEqual([x.args[0] for x in generate.call_args_list],["design"])
            self.assertEqual(generate.call_args.args[2],"luna")

    def test_parallel(self):
        (t.LOCAL/"google-active").touch()
        barrier=threading.Barrier(3)
        def fake(r,p):
            barrier.wait(timeout=15)
            return {t.AREAS[r][0]+"/probe.md":r}
        ids=[self.add(r) for r in t.ROLES]
        follow=self.add("qa",ids)
        self.assertFalse(t.ready(self.c,t.job(self.c,follow)))
        t.dispatch(fake)
        for i in ids: t.accept(self.c,i)
        self.assertTrue(t.ready(self.c,t.job(self.c,follow)))
        for r in t.ROLES:
            self.assertEqual((t.ROOT/t.AREAS[r][0]/"probe.md").read_text().strip(),r)
        t.worker(follow,lambda r,p:{"tests/regression/probe.md":"zweite Runde"})
        t.accept(self.c,follow)

    def test_invalid(self):
        for name in ["../secret.md","tests/regression/test.ts","docs/music/../x.md","docs/music/NUL.md"]:
            with self.assertRaises(ValueError): t.validate(name,"dev")
        i=self.add("dev")
        with self.assertRaises(ValueError): t.worker(i,lambda r,p:{"tests/regression/test.ts":"x"})
        self.assertEqual(t.job(self.c,i)["state"],"blockiert")
        self.assertEqual(t.git("status","--porcelain",cwd=t.tree("dev")),"")

    def test_budget(self):
        i=self.add("design")
        with self.c:
            for _ in range(json.loads((t.ROOT/"budget.json").read_text())["design"][0]): self.c.execute("INSERT INTO calls VALUES(?,?,?)",("design",t.time.time(),i))
        with self.assertRaisesRegex(ValueError,"Budget"): t.worker(i,lambda r,p:self.fail())
        self.assertEqual(t.remaining(self.c,"design")[0],0)

if __name__=="__main__": unittest.main()
