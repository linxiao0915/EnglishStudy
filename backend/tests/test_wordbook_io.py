"""使用临时词典与内存工作簿验证独立词书导入。"""
from io import BytesIO
import json

from openpyxl import Workbook
import pytest

from app.db.database import Database
from app.services.dictionary_service import DictionaryService
from app.services.word_atlas_service import WordAtlasService
from app.services.wordbook_io import export_words, parse_words


@pytest.fixture
def parse(tmp_path):
    dictionary = DictionaryService(Database(tmp_path / "test.db"), tmp_path)
    dictionary.ensure_indexed()
    atlas = WordAtlasService(tmp_path, dictionary)
    atlas.entries["apple"] = {"us": "/æpl/", "senses": [{"zh": "苹果"}], "ex": [{"en": "Eat an apple."}]}

    def read(data, name="words.txt"):
        return parse_words(data.encode() if isinstance(data, str) else data, name, dictionary, atlas)
    return read


def test_lookup_and_merge_before_completion(parse):
    report = parse("apple\n  APPLE,水果\nstudy\nTEST   WORD\ntest word\n123\n")
    assert report["duplicates"] == 2 and report["skipped"] == 1 and report["missing"] == 1
    apple, study, unknown = report["words"]
    assert apple == {"word": "apple", "meaning": "水果", "phonetic": "/æpl/", "example": "Eat an apple."}
    assert study["phonetic"] and study["meaning"] == "学习；研究"
    assert unknown["word"] == "TEST WORD" and unknown["meaning"] == ""


def test_table_and_anki(parse):
    row, = parse('中文释义,单词,例句,音标\n"苹果,果实",apple,A red apple.,/a/'.encode("gbk"), "fruit.CSV")["words"]
    assert row == {"word": "apple", "meaning": "苹果,果实", "example": "A red apple.", "phonetic": "/a/"}
    text = "#separator:tab\n#html:true\n#columns:Word\tPhonetic\tMeaning\tContext\n<b>apple</b>\t/a/\t苹果\tAn apple."
    anki, = parse(text, "a.tsv")["words"]
    assert anki["example"] == "An apple." and anki["meaning"] == "苹果" and anki["word"] == "apple"


def test_json_and_excel(parse):
    payload = ["study", {"word": "Tree", "translations": [{"translation": "树"}]}]
    assert parse(json.dumps(payload), "words.json")["words"][1]["meaning"] == "树"
    wb = Workbook()
    wb.active.append(["英文", "中文"])
    wb.active.append(["apple", "果实"])
    wb.active.append(["study"])
    data = BytesIO()
    wb.save(data)
    first, second = parse(data.getvalue(), "words.xlsx")["words"]
    assert first["meaning"] == "果实" and second["meaning"] == "学习；研究"


def test_tsv_formula_roundtrip(parse):
    word = {"word": "travel", "meaning": '=SUM(1,2)', "phonetic": "@a", "example": "+hello!"}
    tsv = export_words([{**word, "profile_id": "private"}])
    assert tsv.startswith(b"\xef\xbb\xbf") and b"private" not in tsv and b"\t'=SUM" in tsv and b"\t'@a" in tsv
    assert parse(tsv, "words.tsv")["words"] == [word]


@pytest.mark.parametrize("data, name", [
    ("", "test.txt"), (b"bad", "test.xlsx"), (b"bad", "test.xls"), ("{", "test.json"),
    ("A"*151, "test.csv"), ("=BAD", "test.txt"), ("123", "test.txt"),
    ('"unclosed', "test.csv"), ("a", "test.pdf"),
])
def test_invalid_input(parse, data, name):
    with pytest.raises(ValueError):
        parse(data, name)


def test_size_limit(parse):
    with pytest.raises(ValueError, match="10 MB"):
        parse(b"a"*10_485_761)
    with pytest.raises(ValueError, match="10,000"):
        parse("\n".join(f"word{i}" for i in range(10001)))
