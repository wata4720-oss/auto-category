"""画像日付別整理 - コアロジック (GUI非依存)"""

import os
import shutil
from datetime import datetime
from pathlib import Path

from PIL import Image
from PIL.ExifTags import Base as ExifBase

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif",
    ".webp", ".heic", ".heif", ".raw", ".cr2", ".nef", ".arw",
}


def get_date_from_exif(filepath: str) -> datetime | None:
    """EXIF情報から撮影日時を取得する。取得できなければNoneを返す。"""
    try:
        with Image.open(filepath) as img:
            exif_data = img.getexif()
            if not exif_data:
                return None

            for tag_id in (ExifBase.DateTimeOriginal, ExifBase.DateTimeDigitized, ExifBase.DateTime):
                value = exif_data.get(tag_id)
                if value:
                    return datetime.strptime(value, "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return None


def get_date_from_file(filepath: str) -> datetime:
    """ファイルの更新日時を取得する。"""
    mtime = os.path.getmtime(filepath)
    return datetime.fromtimestamp(mtime)


def get_image_date(filepath: str) -> datetime:
    """画像の日付を取得する。EXIF優先、なければファイル更新日時。"""
    exif_date = get_date_from_exif(filepath)
    if exif_date:
        return exif_date
    return get_date_from_file(filepath)


def is_image_file(filepath: str) -> bool:
    """画像ファイルかどうかを判定する。"""
    return Path(filepath).suffix.lower() in IMAGE_EXTENSIONS


def build_dest_path(output_dir: str, date: datetime, filename: str) -> str:
    """年/月/日の階層構造で出力先パスを生成する。"""
    date_dir = os.path.join(
        output_dir,
        str(date.year),
        f"{date.month:02d}",
        f"{date.day:02d}",
    )
    return os.path.join(date_dir, filename)


def resolve_conflict(dest_path: str) -> str:
    """同名ファイルが存在する場合、連番を付与して重複を回避する。"""
    if not os.path.exists(dest_path):
        return dest_path

    base, ext = os.path.splitext(dest_path)
    counter = 1
    while True:
        new_path = f"{base}_{counter}{ext}"
        if not os.path.exists(new_path):
            return new_path
        counter += 1


def organize_images(
    source_dir: str,
    output_dir: str,
    move: bool = False,
    on_progress=None,
) -> dict:
    """
    画像ファイルを日付ごとにフォルダ分けする。

    Args:
        source_dir: 画像があるフォルダ
        output_dir: 整理先のルートフォルダ
        move: Trueなら移動、Falseならコピー
        on_progress: 進捗コールバック (current, total, filename)

    Returns:
        結果の辞書 {processed, skipped, errors}
    """
    results = {"processed": 0, "skipped": 0, "errors": []}

    files = [
        f for f in os.listdir(source_dir)
        if os.path.isfile(os.path.join(source_dir, f)) and is_image_file(f)
    ]

    total = len(files)
    if total == 0:
        return results

    for i, filename in enumerate(files):
        src_path = os.path.join(source_dir, filename)
        try:
            date = get_image_date(src_path)
            dest_path = build_dest_path(output_dir, date, filename)
            dest_path = resolve_conflict(dest_path)

            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            if move:
                shutil.move(src_path, dest_path)
            else:
                shutil.copy2(src_path, dest_path)

            results["processed"] += 1
        except Exception as e:
            results["errors"].append(f"{filename}: {e}")

        if on_progress:
            on_progress(i + 1, total, filename)

    return results
