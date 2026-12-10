# -*- coding: utf-8 -*-
import sqlite3, tempfile, unittest
from pathlib import Path
import product_tools

class ProductToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.old_root,self.old_backup=product_tools.ROOT,product_tools.BACKUP_DIR
        product_tools.ROOT=self.root
        product_tools.BACKUP_DIR=self.root/"data"/"backup"
        (self.root/"data").mkdir()
        (self.root/"agent divar"/"data").mkdir(parents=True)
        with sqlite3.connect(self.root/"data"/"amlak.sqlite3") as con:
            con.execute("CREATE TABLE listings(id INTEGER PRIMARY KEY, title TEXT)")
            con.execute("INSERT INTO listings(title) VALUES('ملک آزمایشی')")
        with sqlite3.connect(self.root/"agent divar"/"data"/"leads.sqlite3") as con:
            con.execute("CREATE TABLE leads(id INTEGER PRIMARY KEY, title TEXT)")
            con.execute("INSERT INTO leads(title) VALUES('سرنخ آزمایشی')")
        with sqlite3.connect(self.root/"data"/"automation.sqlite3") as con:
            con.execute("CREATE TABLE tasks(id INTEGER PRIMARY KEY, status TEXT)")
            con.execute("INSERT INTO tasks(status) VALUES('queued')")
        (self.root/"config.json").write_text('{"city_name":"دزفول"}',encoding="utf-8")
    def tearDown(self):
        product_tools.ROOT,product_tools.BACKUP_DIR=self.old_root,self.old_backup
        self.temp.cleanup()

    def test_backup_restore_roundtrip(self):
        archive=product_tools.create_backup(self.root/"transfer.zip")
        with sqlite3.connect(self.root/"data"/"amlak.sqlite3") as con: con.execute("DELETE FROM listings")
        (self.root/"config.json").unlink()
        restored=product_tools.restore_backup(archive)
        self.assertIn("data/amlak.sqlite3",restored)
        self.assertIn("data/automation.sqlite3",restored)
        self.assertIn("config.json",restored)
        self.assertTrue((self.root/"config.json").exists())
        with sqlite3.connect(self.root/"data"/"amlak.sqlite3") as con:
            self.assertEqual(con.execute("SELECT title FROM listings").fetchone()[0],"ملک آزمایشی")

    def test_tampered_archive_is_rejected(self):
        archive=product_tools.create_backup(self.root/"transfer.zip")
        import zipfile
        with zipfile.ZipFile(archive,"a") as z: z.writestr("data/amlak.sqlite3","tampered")
        with self.assertRaises(ValueError): product_tools.restore_backup(archive)

if __name__=="__main__": unittest.main()
