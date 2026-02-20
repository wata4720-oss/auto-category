"""画像日付別整理ツール - ダウンロードフォルダの画像を日付ごとにフォルダ分けする"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from threading import Thread

from organizer_core import organize_images


class ImageOrganizerApp:
    """画像日付別整理ツールのGUIアプリケーション"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("画像日付別整理ツール")
        self.root.geometry("600x480")
        self.root.resizable(False, False)

        self._build_ui()
        self._set_defaults()

    def _set_defaults(self):
        """デフォルト値を設定する。"""
        downloads = str(Path.home() / "Downloads")
        if os.path.isdir(downloads):
            self.source_var.set(downloads)

        default_output = str(Path.home() / "Pictures" / "Organized")
        self.output_var.set(default_output)

    def _build_ui(self):
        """UIを構築する。"""
        main = ttk.Frame(self.root, padding=20)
        main.pack(fill=tk.BOTH, expand=True)

        # タイトル
        title = ttk.Label(main, text="画像日付別整理ツール", font=("", 16, "bold"))
        title.pack(pady=(0, 15))

        desc = ttk.Label(
            main,
            text="ダウンロードフォルダの画像をEXIF撮影日 (または更新日) で\n年/月/日フォルダに自動整理します。",
            justify=tk.CENTER,
        )
        desc.pack(pady=(0, 15))

        # 入力元フォルダ
        src_frame = ttk.LabelFrame(main, text="入力元フォルダ", padding=8)
        src_frame.pack(fill=tk.X, pady=5)

        self.source_var = tk.StringVar()
        src_entry = ttk.Entry(src_frame, textvariable=self.source_var)
        src_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(src_frame, text="参照...", command=self._browse_source).pack(side=tk.RIGHT)

        # 出力先フォルダ
        out_frame = ttk.LabelFrame(main, text="出力先フォルダ", padding=8)
        out_frame.pack(fill=tk.X, pady=5)

        self.output_var = tk.StringVar()
        out_entry = ttk.Entry(out_frame, textvariable=self.output_var)
        out_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(out_frame, text="参照...", command=self._browse_output).pack(side=tk.RIGHT)

        # オプション
        opt_frame = ttk.Frame(main)
        opt_frame.pack(fill=tk.X, pady=10)

        self.move_var = tk.BooleanVar(value=False)
        ttk.Radiobutton(opt_frame, text="コピー (元ファイルを残す)", variable=self.move_var, value=False).pack(side=tk.LEFT, padx=(0, 20))
        ttk.Radiobutton(opt_frame, text="移動 (元ファイルを削除)", variable=self.move_var, value=True).pack(side=tk.LEFT)

        # 実行ボタン
        self.run_button = ttk.Button(
            main,
            text="整理を実行",
            command=self._run_organize,
        )
        self.run_button.pack(pady=15, ipadx=30, ipady=8)

        # プログレスバー
        self.progress = ttk.Progressbar(main, mode="determinate", length=540)
        self.progress.pack(fill=tk.X, pady=(0, 5))

        # ステータス
        self.status_var = tk.StringVar(value="準備完了")
        ttk.Label(main, textvariable=self.status_var, foreground="gray").pack()

    def _browse_source(self):
        path = filedialog.askdirectory(title="入力元フォルダを選択")
        if path:
            self.source_var.set(path)

    def _browse_output(self):
        path = filedialog.askdirectory(title="出力先フォルダを選択")
        if path:
            self.output_var.set(path)

    def _run_organize(self):
        source = self.source_var.get().strip()
        output = self.output_var.get().strip()

        if not source or not os.path.isdir(source):
            messagebox.showerror("エラー", "有効な入力元フォルダを指定してください。")
            return
        if not output:
            messagebox.showerror("エラー", "出力先フォルダを指定してください。")
            return

        self.run_button.config(state=tk.DISABLED)
        self.progress["value"] = 0

        def on_progress(current, total, filename):
            self.root.after(0, self._update_progress, current, total, filename)

        def task():
            results = organize_images(
                source_dir=source,
                output_dir=output,
                move=self.move_var.get(),
                on_progress=on_progress,
            )
            self.root.after(0, self._on_complete, results)

        Thread(target=task, daemon=True).start()

    def _update_progress(self, current, total, filename):
        pct = (current / total) * 100
        self.progress["value"] = pct
        self.status_var.set(f"処理中... ({current}/{total}) {filename}")

    def _on_complete(self, results):
        self.run_button.config(state=tk.NORMAL)
        self.progress["value"] = 100

        processed = results["processed"]
        errors = results["errors"]

        if errors:
            error_msg = "\n".join(errors[:10])
            if len(errors) > 10:
                error_msg += f"\n... 他 {len(errors) - 10} 件"
            messagebox.showwarning(
                "完了 (一部エラー)",
                f"{processed} 件の画像を整理しました。\n\nエラー ({len(errors)} 件):\n{error_msg}",
            )
        elif processed == 0:
            messagebox.showinfo("完了", "対象の画像ファイルが見つかりませんでした。")
        else:
            action = "移動" if self.move_var.get() else "コピー"
            messagebox.showinfo("完了", f"{processed} 件の画像を{action}しました。")

        self.status_var.set("完了")

    def run(self):
        self.root.mainloop()


def main():
    app = ImageOrganizerApp()
    app.run()


if __name__ == "__main__":
    main()
