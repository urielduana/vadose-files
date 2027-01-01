import os, subprocess, tempfile, unittest, zipfile
from pathlib import Path
TOOL = Path(__file__).resolve().parents[1] / "bin/files-content"
FILES = TOOL.with_name("vadose-files")


class ContentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.home = Path(self.tmp.name); self.one = self.home / "OneDrive"
        self.one.mkdir(); self.env = dict(os.environ, HOME=str(self.home), XDG_CACHE_HOME=str(self.home / ".cache"))
    def tearDown(self): self.tmp.cleanup()
    def put(self, name, text):
        p = self.one / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text); return p
    def zip(self, name, part, xml):
        with zipfile.ZipFile(self.one / name, "w") as z: z.writestr(part, xml)
    def run_tool(self, *args, tool=TOOL, **env):
        return subprocess.run([str(tool), *args], env=dict(self.env, **env), capture_output=True, text=True, timeout=30)
    def find(self, query, folder=""):
        r = self.run_tool("search", VADOSE_FILES_QUERY=query, VADOSE_FILES_FOLDER=folder)
        self.assertEqual(r.stderr, ""); return r.stdout.split("\n")[:-1]

    def test_formats_accents_prefix_and_odd_queries(self):
        self.put("a/nota.txt", "Declaración anual del SAT")
        (self.one / "viejo.txt").write_bytes("Camión rojo".encode("cp1252"))
        self.zip("d.docx", "word/document.xml", "<w:p><w:t>Contra</w:t><w:t>to laboral</w:t></w:p><w:p><w:t>firma</w:t></w:p>")
        self.zip("x.xlsx", "xl/sharedStrings.xml", "<si><t>Presupuesto</t></si><si><t>marzo</t></si>")
        self.zip("p.pptx", "ppt/slides/slide1.xml", "<a:p><a:t>Diapositiva</a:t></a:p>")
        self.put("roto.docx", "no es un zip")
        self.assertIn("documents=6 read=6 failed=1", self.run_tool("update").stdout)
        self.assertEqual(self.find("declaracion SAT"), ["OneDrive/a/nota.txt"])
        self.assertEqual(self.find("DECLARACIÓN an"), ["OneDrive/a/nota.txt"])
        self.assertEqual(self.find("camion"), ["OneDrive/viejo.txt"])
        self.assertEqual(self.find("contrato firm"), ["OneDrive/d.docx"])
        self.assertEqual(self.find("presupuesto marzo"), ["OneDrive/x.xlsx"])
        self.assertEqual(self.find("diaposi"), ["OneDrive/p.pptx"])
        self.assertEqual(self.find("declaracion", "OneDrive/b"), [])
        for odd in ('"', "a", 'sat" OR "x', "NEAR(", "* - ^", "ñ" * 9): self.find(odd)

    def test_never_reads_secret_places(self):
        names = ["01 Personal/Contraseñas/x.txt", "Hoja de emergencia.txt", "mis_claves.txt", "Passwords.md", "KeePass/a.txt",
                 "recovery-codes.txt", "códigos de respaldo.txt", "wallet.txt", "api key.txt", "PIN banco.txt", "Credenciales/b.md"]
        for n in names: self.put(n, "palabraunica")
        self.put("Contrato de opinion.txt", "palabraunica"); self.put("servidor.txt", "-----BEGIN RSA PRIVATE KEY----- palabraunica")
        self.run_tool("update")
        self.assertEqual(self.find("palabraunica"), ["OneDrive/Contrato de opinion.txt"])
        raw = (self.home / ".cache/vadose-files/content.db").read_bytes()
        for word in ("emergencia", "claves", "wallet", "Credenciales"): self.assertNotIn(word.encode(), raw)

    def test_changes_removals_links_and_permissions(self):
        p = self.put("uno.txt", "primero"); self.put("dos.txt", "segundo")
        out = self.home / "fuera.txt"; out.write_text("externo"); (self.one / "enlace.txt").symlink_to(out)
        self.run_tool("update"); self.assertEqual(self.find("externo"), [])
        db = self.home / ".cache/vadose-files/content.db"
        self.assertEqual(db.stat().st_mode & 0o777, 0o600); self.assertEqual(db.parent.stat().st_mode & 0o777, 0o700)
        self.assertIn("fresh", self.run_tool("update", "3600").stdout); self.assertIn("read=0", self.run_tool("update").stdout)
        p.write_text("cambiado ahora"); (self.one / "dos.txt").unlink(); self.run_tool("update")
        self.assertEqual((self.find("primero"), self.find("cambiado"), self.find("segundo")), ([], ["OneDrive/uno.txt"], []))
        (self.one / "enlace.txt").unlink(); p.unlink()
        self.assertIn("unavailable", self.run_tool("update").stdout); self.assertEqual(self.find("cambiado"), ["OneDrive/uno.txt"])

    def test_names_then_text_then_loose_matches(self):
        self.put("Facturas/otro.txt", "nada"); self.put("factura.txt", "nada"); self.put("notas.txt", "pago de la factura"); self.put("fxaxcxtxuxrxa.txt", "nada")
        self.assertEqual(self.run_tool("cloud", tool=FILES).stdout.split("\n")[0], "cloud built"); self.run_tool("index", "0", tool=FILES)
        r = self.run_tool("--root", str(self.home), "search", tool=FILES, VADOSE_FILES_QUERY="factura")
        self.assertEqual([x for x in r.stdout.split("\n")[:-1] if x != "OneDrive/Facturas/"], ["OneDrive/factura.txt", "\x01OneDrive/notas.txt", "OneDrive/Facturas/otro.txt", "OneDrive/fxaxcxtxuxrxa.txt"])
        r = self.run_tool("--root", str(self.home), "search", tool=FILES, VADOSE_FILES_QUERY="factura", VADOSE_FILES_FOLDER="OneDrive")
        self.assertIn("\x01OneDrive/notas.txt", r.stdout.split("\n")[:3]); self.assertEqual(r.stderr, "")
        self.assertEqual([p.name for p in (self.home / ".cache/vadose-files").glob("search.*")], [])

    def test_onedrive_list_survives_an_unmounted_folder(self):
        self.put("sub/nube.txt", "x"); (self.home / "local.txt").write_text("x"); (self.home / "otro").mkdir()
        (self.home / "otro/OneDrive").mkdir(); (self.home / "otro/OneDrive/a.txt").write_text("x")
        names = lambda: sorted(self.run_tool("search", tool=FILES).stdout.split())
        self.run_tool("index", "0", tool=FILES); self.assertEqual(names(), ["local.txt", "otro/OneDrive/a.txt"])
        self.run_tool("cloud", tool=FILES); self.run_tool("index", "0", tool=FILES)
        self.assertEqual(names(), ["OneDrive/sub/nube.txt", "local.txt", "otro/OneDrive/a.txt"])
        import shutil; shutil.rmtree(self.one / "sub")
        self.run_tool("cloud", tool=FILES); self.run_tool("index", "0", tool=FILES)
        self.assertIn("OneDrive/sub/nube.txt", names())
        r = self.run_tool("search", tool=FILES, VADOSE_FILES_QUERY="OneDrive"); self.assertIn("OneDrive/", r.stdout.split("\n"))

    def test_skipped_folder_is_found_by_name_only(self):
        c = self.home / ".config/vadose-files/skip"; c.parent.mkdir(parents=True); c.write_text("Documents/Receipts\n")
        self.put("Documents/Receipts/recibo.txt", "palabraunica"); self.put("Documents/otro/Receipts/a.txt", "palabraunica")
        self.run_tool("cloud", tool=FILES); self.run_tool("index", "0", tool=FILES)
        self.assertEqual(self.find("palabraunica"), ["OneDrive/Documents/otro/Receipts/a.txt"])
        self.assertIn("OneDrive/Documents/Receipts/recibo.txt", self.run_tool("search", tool=FILES, VADOSE_FILES_QUERY="recibo").stdout)

    def test_pause_reads_nothing_new(self):
        self.put("uno.txt", "primero"); self.run_tool("update"); self.put("dos.txt", "segundo")
        (self.home / ".cache/vadose-files/content.paused").touch()
        self.assertIn("paused", self.run_tool("update").stdout)
        self.assertEqual((self.find("primero"), self.find("segundo")), (["OneDrive/uno.txt"], []))

    def test_preview_stays_off_for_secret_files(self):
        p = self.put("Contraseñas/hoja.txt", "palabraunica")
        r = self.run_tool("preview", tool=TOOL.with_name("files-support"), VADOSE_FILES_PATH=str(p), VADOSE_FILES_ROOT=str(self.home))
        self.assertIn('"ok": true', r.stdout); self.assertNotIn("palabraunica", r.stdout); self.assertIn("Preview is off", r.stdout)


if __name__ == "__main__": unittest.main()
