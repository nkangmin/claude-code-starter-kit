"""Fast check: TOML and XML."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parent.parent / "setup" / "hooks"
sys.dont_write_bytecode = True
sys.path.insert(0, str(HOOKS))
import workbench_fast_check as fast  # noqa: E402

CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <!-- 한국어 주석 -->
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <Description>한국어 설명</Description>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />
  </ItemGroup>
</Project>
"""


class Formats(unittest.TestCase):
    def check(self, name, content):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, name)
            path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
            return fast.check(str(path))

    def test_good_xml_is_silent(self):
        for name, content in (("a.csproj", CSPROJ), ("bom.csproj", b"\xef\xbb\xbf" + CSPROJ.encode("utf-8")),
                              ("u16.xml", CSPROJ.encode("utf-16")),
                              ("kr.xml", '<?xml version="1.0" encoding="euc-kr"?><a>한글</a>'.encode("euc-kr")),
                              ("a.props", "<Project/>"), ("a.targets", "<Project/>"),
                              ("a.svg", '<svg xmlns="http://www.w3.org/2000/svg"><text>글</text></svg>')):
            self.assertIsNone(self.check(name, content), name)

    def test_bad_xml_gives_place_without_content(self):
        for name, content in (("a.csproj", "<Project>\n  <비밀태그>\n</Project>"),
                              ("b.xml", "<a>\n  &secretname;</a>"),
                              ("c.svg", '<svg>\n<g secretname="1" secretname="2"/></svg>'),
                              ("kr.xml", '<?xml version="1.0" encoding="euc-kr"?>\n<a><비밀></a>'.encode("euc-kr"))):
            problem = self.check(name, content)
            self.assertRegex(problem or "", r"^line \d+, column \d+: ", name)
            self.assertNotIn("secretname", problem, name)
            self.assertNotIn("비밀", problem, name)
            self.assertNotIn("\n", problem, name)

    def test_declarations_and_large_files_are_skipped(self):
        bomb = '<!DOCTYPE a [<!ENTITY x "xxxxxxxx">]><a>&x;'
        for name, content in (("a.xml", bomb), ("b.xml", bomb.encode("utf-16")), ("c.svg", "<!DOCTYPE svg><svg>"),
                              ("big.xml", "<a>" * 400_000)):
            self.assertIsNone(self.check(name, content), name)

    @unittest.skipIf(fast.tomllib is None, "needs tomllib")
    def test_toml(self):
        good = '# 설명\n[project]\nname = "한글"\n'
        self.assertIsNone(self.check("a.toml", good))
        self.assertIsNone(self.check("b.toml", b"\xef\xbb\xbf" + good.encode("utf-8")))
        for content in ('x = 1\ny = secretname\n', '[a.secretname]\n[a.secretname]\n',
                        'a = {b = 1}\n[a.secretname]\n', 'secretname = 1\nsecretname = 2\n', 'k = "열림'):
            problem = self.check("c.toml", content)
            self.assertRegex(problem or "", r"^(line \d+, column \d+|end of document): ", content)
            self.assertNotIn("secretname", problem, content)

    def test_toml_without_tomllib_is_silent(self):
        with mock.patch.object(fast, "tomllib", None):
            self.assertIsNone(self.check("a.toml", "= broken"))


if __name__ == "__main__":
    unittest.main()
