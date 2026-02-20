"""image_organizer のユニットテスト"""

import os
import tempfile
import shutil
from datetime import datetime
from unittest.mock import patch

from PIL import Image

from organizer_core import (
    get_date_from_exif,
    get_date_from_file,
    get_image_date,
    is_image_file,
    build_dest_path,
    resolve_conflict,
    organize_images,
)


def create_test_image(path: str, with_exif: bool = False, exif_date: str = "2024:06:15 10:30:00"):
    """テスト用の画像ファイルを作成する。"""
    img = Image.new("RGB", (100, 100), color="red")
    if with_exif:
        from PIL.ExifTags import Base as ExifBase
        exif = img.getexif()
        exif[ExifBase.DateTimeOriginal] = exif_date
        img.save(path, exif=exif)
    else:
        img.save(path)


class TestIsImageFile:
    def test_jpg(self):
        assert is_image_file("photo.jpg") is True

    def test_jpeg(self):
        assert is_image_file("photo.JPEG") is True

    def test_png(self):
        assert is_image_file("screenshot.png") is True

    def test_gif(self):
        assert is_image_file("animation.gif") is True

    def test_webp(self):
        assert is_image_file("image.webp") is True

    def test_not_image(self):
        assert is_image_file("document.pdf") is False

    def test_text_file(self):
        assert is_image_file("readme.txt") is False

    def test_no_extension(self):
        assert is_image_file("noext") is False


class TestBuildDestPath:
    def test_basic(self):
        result = build_dest_path("/output", datetime(2024, 1, 5, 12, 0), "photo.jpg")
        assert result == os.path.join("/output", "2024", "01", "05", "photo.jpg")

    def test_december(self):
        result = build_dest_path("/out", datetime(2023, 12, 31, 0, 0), "img.png")
        assert result == os.path.join("/out", "2023", "12", "31", "img.png")


class TestResolveConflict:
    def test_no_conflict(self, tmp_path):
        dest = str(tmp_path / "photo.jpg")
        assert resolve_conflict(dest) == dest

    def test_with_conflict(self, tmp_path):
        dest = str(tmp_path / "photo.jpg")
        # 元ファイルを作成して競合させる
        with open(dest, "w") as f:
            f.write("dummy")
        result = resolve_conflict(dest)
        assert result == str(tmp_path / "photo_1.jpg")

    def test_multiple_conflicts(self, tmp_path):
        dest = str(tmp_path / "photo.jpg")
        for i in ["", "_1", "_2"]:
            with open(str(tmp_path / f"photo{i}.jpg"), "w") as f:
                f.write("dummy")
        result = resolve_conflict(dest)
        assert result == str(tmp_path / "photo_3.jpg")


class TestGetDateFromExif:
    def test_with_exif(self, tmp_path):
        path = str(tmp_path / "exif.jpg")
        create_test_image(path, with_exif=True, exif_date="2024:06:15 10:30:00")
        date = get_date_from_exif(path)
        assert date is not None
        assert date.year == 2024
        assert date.month == 6
        assert date.day == 15

    def test_without_exif(self, tmp_path):
        path = str(tmp_path / "no_exif.png")
        create_test_image(path, with_exif=False)
        date = get_date_from_exif(path)
        assert date is None

    def test_invalid_file(self, tmp_path):
        path = str(tmp_path / "bad.jpg")
        with open(path, "w") as f:
            f.write("not an image")
        date = get_date_from_exif(path)
        assert date is None


class TestGetImageDate:
    def test_prefers_exif(self, tmp_path):
        path = str(tmp_path / "exif.jpg")
        create_test_image(path, with_exif=True, exif_date="2020:01:01 00:00:00")
        date = get_image_date(path)
        assert date.year == 2020

    def test_fallback_to_mtime(self, tmp_path):
        path = str(tmp_path / "no_exif.png")
        create_test_image(path, with_exif=False)
        date = get_image_date(path)
        # ファイル更新日時が返ること（今日の日付に近いはず）
        assert date.year == datetime.now().year


class TestOrganizeImages:
    def test_copy_mode(self, tmp_path):
        src = tmp_path / "source"
        out = tmp_path / "output"
        src.mkdir()

        create_test_image(str(src / "a.jpg"), with_exif=True, exif_date="2024:03:10 08:00:00")
        create_test_image(str(src / "b.png"), with_exif=False)

        results = organize_images(str(src), str(out), move=False)

        assert results["processed"] == 2
        assert len(results["errors"]) == 0
        # 元ファイルが残っていること
        assert os.path.exists(str(src / "a.jpg"))
        assert os.path.exists(str(src / "b.png"))
        # 出力先に 2024/03/10/a.jpg が存在すること
        assert os.path.exists(str(out / "2024" / "03" / "10" / "a.jpg"))

    def test_move_mode(self, tmp_path):
        src = tmp_path / "source"
        out = tmp_path / "output"
        src.mkdir()

        create_test_image(str(src / "a.jpg"), with_exif=True, exif_date="2024:03:10 08:00:00")

        results = organize_images(str(src), str(out), move=True)

        assert results["processed"] == 1
        # 元ファイルが消えていること
        assert not os.path.exists(str(src / "a.jpg"))

    def test_no_images(self, tmp_path):
        src = tmp_path / "source"
        out = tmp_path / "output"
        src.mkdir()

        # テキストファイルのみ
        with open(str(src / "readme.txt"), "w") as f:
            f.write("hello")

        results = organize_images(str(src), str(out))
        assert results["processed"] == 0

    def test_progress_callback(self, tmp_path):
        src = tmp_path / "source"
        out = tmp_path / "output"
        src.mkdir()

        create_test_image(str(src / "a.jpg"), with_exif=True)
        create_test_image(str(src / "b.jpg"), with_exif=True)

        calls = []

        def on_progress(current, total, filename):
            calls.append((current, total, filename))

        organize_images(str(src), str(out), on_progress=on_progress)
        assert len(calls) == 2
        assert calls[-1][0] == calls[-1][1]  # last call: current == total

    def test_duplicate_filenames(self, tmp_path):
        src = tmp_path / "source"
        out = tmp_path / "output"
        src.mkdir()

        # 同じ日付の同名ファイルを想定: 出力先に先に配置
        out_day = out / "2024" / "06" / "15"
        out_day.mkdir(parents=True)
        create_test_image(str(out_day / "dup.jpg"))

        create_test_image(str(src / "dup.jpg"), with_exif=True, exif_date="2024:06:15 12:00:00")

        results = organize_images(str(src), str(out))
        assert results["processed"] == 1
        # dup_1.jpg として保存されること
        assert os.path.exists(str(out_day / "dup_1.jpg"))
