import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import shutil
import json
import queue
import threading
from pathlib import Path, PurePosixPath
from datetime import datetime

from config import (
    CHAT_FOLDER_NAME,
    GIT_USER_NICK_NAME,
    OWNER_MANIFEST_NAME,
    REPOSITORY_FOLDER,
    REPOSITORY_URL,
    PROJECTS_FOLDER_NAME,
    UPLOAD_FOLDER_NAME,
)


COLORS = {
    "background": "#F3F6FB",
    "surface": "#FFFFFF",
    "navy": "#14243A",
    "text": "#1D2D42",
    "muted": "#718096",
    "border": "#E2E8F0",
    "blue": "#356CF6",
    "blue_hover": "#2459DC",
    "green": "#15966A",
}


class GitHubManager:
    def __init__(self, root):
        self.root = root
        self.root.title("נתיב מהיר | העלאת קבצים")
        self.root.geometry("1080x760")
        self.root.minsize(850, 620)
        self.root.configure(bg=COLORS["background"])

        self.repo_path = None
        self.repo_url = tk.StringVar(value=REPOSITORY_URL)
        self.status_text = tk.StringVar(value="בחר קובץ או תיקייה כדי להתחיל")
        self.expiration_check_running = False
        self.upload_in_progress = False

        self.build_ui()
        self.root.after(5000, self.check_expired_uploads)

    def build_ui(self):
        header = tk.Frame(self.root, bg=COLORS["navy"], height=112)
        header.pack(fill="x")
        header.pack_propagate(False)
        header_content = tk.Frame(header, bg=COLORS["navy"])
        header_content.pack(fill="both", expand=True, padx=24, pady=8)
        brand_text = tk.Frame(header_content, bg=COLORS["navy"])
        brand_text.pack(side="right", fill="y")
        tk.Label(
            brand_text,
            text="נתיב מהיר",
            font=("Arial", 28, "bold"),
            fg="white",
            bg=COLORS["navy"],
            anchor="e",
        ).pack(anchor="e", pady=(8, 2))
        tk.Label(
            brand_text,
            text="נהנים מהדרך — הקבצים כבר בדרך",
            font=("Arial", 13),
            fg="#C8D4E4",
            bg=COLORS["navy"],
            anchor="e",
        ).pack(anchor="e", padx=2)
        brand_art = tk.Canvas(
            header_content,
            width=210,
            height=96,
            bg=COLORS["navy"],
            highlightthickness=0,
        )
        brand_art.pack(side="left", padx=28)
        brand_art.create_line(8, 84, 202, 84, fill="#49647C", width=3)
        brand_art.create_rectangle(
            15, 30, 132, 75, fill="#EAF8FF", outline="#72D7FF", width=2
        )
        brand_art.create_polygon(
            106, 30, 132, 42, 132, 75, 106, 75,
            fill="#C5EBFA",
            outline="#72D7FF",
            width=2,
        )
        brand_art.create_rectangle(
            24, 38, 48, 55, fill="#315B78", outline="#A7E9FF", width=1
        )
        brand_art.create_rectangle(
            54, 38, 78, 55, fill="#315B78", outline="#A7E9FF", width=1
        )
        brand_art.create_rectangle(
            84, 38, 103, 55, fill="#315B78", outline="#A7E9FF", width=1
        )
        brand_art.create_oval(30, 67, 49, 86, fill="#14243A", outline="#B7EFFF", width=2)
        brand_art.create_oval(98, 67, 117, 86, fill="#14243A", outline="#B7EFFF", width=2)
        brand_art.create_text(
            165, 34, text="⚡", font=("Segoe UI Emoji", 22), fill="#FFD166"
        )
        brand_art.create_rectangle(
            146, 50, 192, 72, outline="#73D8FF", width=2
        )
        brand_art.create_rectangle(
            192, 56, 198, 66, fill="#73D8FF", outline="#73D8FF"
        )
        for segment in range(3):
            x1 = 150 + segment * 13
            brand_art.create_rectangle(
                x1,
                54,
                x1 + 9,
                68,
                fill="#4EC9F5",
                outline="#4EC9F5",
            )

        content = tk.Frame(self.root, bg=COLORS["background"])
        content.pack(fill="both", expand=True, padx=28, pady=20)

        repo_card = self.make_card(content)
        repo_card.pack(fill="x", pady=(0, 14))
        tk.Label(
            repo_card,
            text="לאן לשלוח? כתובת GitHub",
            font=("Arial", 13, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
        ).pack(anchor="e", padx=18, pady=(14, 6))
        repo_controls = tk.Frame(repo_card, bg=COLORS["surface"])
        repo_controls.pack(fill="x", padx=16, pady=(0, 14))
        tk.Entry(
            repo_controls,
            textvariable=self.repo_url,
            font=("Arial", 11),
            relief="flat",
            bg="#F6F8FC",
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            justify="left",
        ).pack(side="right", fill="x", expand=True, ipady=10, padx=2)

        actions = tk.Frame(content, bg=COLORS["background"])
        actions.pack(fill="x", pady=(0, 14))
        self.make_button(
            actions, "בחר קובץ ושלח", self.guided_upload_files, "#DDF5EA", "#176B4D", width=20
        ).pack(
            side="right", padx=(8, 0)
        )
        self.make_button(
            actions, "בחר תיקייה ושלח", self.guided_upload_folder, "#E8EEFA", COLORS["text"], width=20
        ).pack(
            side="right", padx=(8, 0)
        )
        self.make_button(
            actions, "צ׳אט קבצים", self.open_chat, "#E7EFFF", COLORS["blue"]
        ).pack(side="right", padx=(8, 0))
        self.make_button(
            actions,
            "מחק את הקבצים שלי",
            self.guided_delete_all_uploads,
            "#FFE3E3",
            "#9E2525",
        ).pack(side="right", padx=(8, 0))
        self.make_button(
            actions, "מחק את הבחירה", self.guided_delete, "#FFF0F0", "#A63838"
        ).pack(side="right", padx=(8, 0))
        workspace = self.make_card(content)
        workspace.pack(fill="both", expand=True)
        workspace_header = tk.Frame(workspace, bg=COLORS["surface"])
        workspace_header.pack(fill="x", padx=18, pady=(14, 8))
        self.make_button(workspace_header, "רענן", self.refresh, "#E8EEFA", COLORS["text"]).pack(
            side="left"
        )
        tk.Label(
            workspace,
            text="הקבצים והתיקיות שבמקום שלך",
            font=("Arial", 15, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
        ).pack(anchor="e", padx=18, pady=(0, 8))

        tree_frame = tk.Frame(workspace, bg=COLORS["surface"])
        tree_frame.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        style = ttk.Style(self.root)
        style.configure(
            "Uploader.Treeview",
            rowheight=30,
            font=("Arial", 10),
            background="white",
            fieldbackground="white",
            foreground=COLORS["text"],
        )
        style.configure(
            "Uploader.Treeview.Heading",
            font=("Arial", 11, "bold"),
            background="#F6F8FC",
            foreground=COLORS["text"],
        )
        self.tree = ttk.Treeview(tree_frame, style="Uploader.Treeview")
        self.tree.pack(fill="both", expand=True)
        self.tree.heading("#0", text="קבצים ותיקיות", anchor="e")
        self.tree.bind("<Double-1>", self.open_item)

        status_bar = tk.Frame(content, bg=COLORS["background"])
        status_bar.pack(fill="x", pady=(10, 0))
        tk.Label(
            status_bar,
            textvariable=self.status_text,
            anchor="e",
            font=("Arial", 9),
            fg=COLORS["muted"],
            bg=COLORS["background"],
        ).pack(side="right", fill="x", expand=True)
        tk.Label(
            status_bar,
            text="לא נשלח דבר בלי לחיצה על 'שלח'",
            font=("Arial", 9),
            fg=COLORS["green"],
            bg=COLORS["background"],
        ).pack(side="left")

    @staticmethod
    def make_card(parent):
        return tk.Frame(
            parent,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )

    @staticmethod
    def make_button(parent, text, command, background, foreground, width=None):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Arial", 10, "bold"),
            bg=background,
            fg=foreground,
            activebackground=COLORS["blue_hover"] if background == COLORS["blue"] else background,
            activeforeground="white" if background == COLORS["blue"] else foreground,
            relief="flat",
            cursor="hand2",
            padx=16,
            pady=11,
            width=width,
            bd=0,
        )

    def run_git(self, *args, cwd=None):
        result = subprocess.run(
            ["git", *args],
            cwd=cwd or self.repo_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout)

        return result.stdout

    def ensure_repo(self):
        repository_url = self.repo_url.get().strip()
        if not repository_url:
            messagebox.showerror("חסרה כתובת", "צריך להוסיף כתובת GitHub למעלה.")
            return False

        destination = self.repository_location()
        parent = destination.parent

        try:
            if destination.exists():
                if not (destination / ".git").exists():
                    raise RuntimeError(
                        f"התיקייה {destination} כבר קיימת ואינה Repository של Git."
                    )
                self.repo_path = destination
                remote_url = self.run_git("remote", "get-url", "origin").strip()
                if self.normalize_repo_url(remote_url) != self.normalize_repo_url(repository_url):
                    raise RuntimeError(
                        "התיקייה המקומית מחוברת לכתובת GitHub אחרת. בדוק את הכתובת למעלה."
                    )
            else:
                parent.mkdir(parents=True, exist_ok=True)
                self.status_text.set("מתחבר ל-GitHub בפעם הראשונה...")
                self.root.update_idletasks()
                self.run_git("clone", repository_url, str(destination), cwd=parent)
                self.repo_path = destination

            self.refresh()
            return True
        except Exception as error:
            self.repo_path = None
            messagebox.showerror("לא הצלחתי להתחבר ל-GitHub", str(error))
            self.status_text.set("לא הצלחנו להתחבר. בדוק את הכתובת והחיבור לאינטרנט.")
            return False

    def repository_location(self):
        repository_url = self.repo_url.get().strip()
        parts = repository_url.rstrip("/").split("/")
        repository_name = parts[-1]
        if repository_name.endswith(".git"):
            repository_name = repository_name[:-4]
        owner_name = parts[-2].split(":")[-1] if len(parts) > 1 else ""
        folder_name = f"{owner_name}_{repository_name}" if owner_name else REPOSITORY_FOLDER
        return Path.home() / "Documents" / "GitHubUploader" / folder_name

    @staticmethod
    def normalize_repo_url(url):
        normalized = url.strip().lower().rstrip("/")
        if normalized.endswith(".git"):
            normalized = normalized[:-4]
        return normalized

    def guided_upload_files(self):
        self.guided_upload("files")

    def guided_upload_folder(self):
        self.guided_upload("folder")

    def guided_upload(self, kind):
        if kind == "files":
            selected = filedialog.askopenfilenames(
                title="בחר מהמחשב את הקובץ או הקבצים להעלאה"
            )
        else:
            folder = filedialog.askdirectory(
                title="בחר מהמחשב את התיקייה להעלאה"
            )
            selected = [folder] if folder else []

        if not selected:
            self.status_text.set("לא נבחרו פריטים. אפשר להתחיל שוב בכפתור ההעלאה.")
            return

        names = ", ".join(Path(item).name for item in selected[:3])
        if len(selected) > 3:
            names += f" ועוד {len(selected) - 3}"
        if not self.confirm_send(
            "לשלוח ל-GitHub?",
            f"בחרת: {names}\n\nהקבצים יישלחו ל-GitHub רק אם תלחץ על 'שלח'.",
        ):
            self.status_text.set("השליחה בוטלה. לא נשלחו קבצים.")
            return

        if not self.ensure_repo() or not self.copy_paths(selected):
            return

        self.push(f"Upload {names}")

    def current_user_name(self):
        return GIT_USER_NICK_NAME.strip()

    @staticmethod
    def same_user(first, second):
        return bool(first and second and first.casefold() == second.casefold())

    def require_current_user(self, parent=None):
        username = self.current_user_name()
        if not username:
            messagebox.showerror(
                "חסר שם משתמש",
                "הגדר שם ייחודי ב-GIT_USER_NICK_NAME בקובץ config.py לפני שימוש בצ׳אט.",
                parent=parent,
            )
            return None
        return username

    def safe_upload_path(self, relative_path):
        if not self.repo_path:
            return None
        relative = PurePosixPath(str(relative_path).replace("\\", "/"))
        allowed_roots = {
            UPLOAD_FOLDER_NAME,
            PROJECTS_FOLDER_NAME,
            CHAT_FOLDER_NAME,
        }
        if (
            relative.is_absolute()
            or len(relative.parts) < 2
            or ".." in relative.parts
            or relative.parts[0] not in allowed_roots
        ):
            return None

        path = self.repo_path
        for part in relative.parts:
            path = path / part
            if path.is_symlink():
                return None
        return path

    def relative_upload_path(self, path):
        try:
            relative = Path(path).relative_to(self.repo_path).as_posix()
        except (TypeError, ValueError):
            return None
        return relative if self.safe_upload_path(relative) is not None else None

    def load_upload_owners(self):
        manifest = self.repo_path / CHAT_FOLDER_NAME / OWNER_MANIFEST_NAME
        if manifest.is_symlink():
            raise RuntimeError("קובץ הבעלות הוא קישור, ולכן לא ניתן לסמוך עליו.")
        if not manifest.exists():
            return {}
        try:
            owners = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"לא ניתן לקרוא את קובץ הבעלות: {error}") from error
        if not isinstance(owners, dict) or any(
            not isinstance(path, str) or not isinstance(owner, str) or not owner.strip()
            for path, owner in owners.items()
        ):
            raise RuntimeError("קובץ הבעלות פגום. לא ניתן לאמת הרשאות משתמש.")
        allowed_roots = {
            UPLOAD_FOLDER_NAME,
            PROJECTS_FOLDER_NAME,
            CHAT_FOLDER_NAME,
        }
        for path in owners:
            relative = PurePosixPath(path)
            if (
                relative.is_absolute()
                or len(relative.parts) < 2
                or ".." in relative.parts
                or relative.parts[0] not in allowed_roots
                or path.startswith(f"{CHAT_FOLDER_NAME}/{OWNER_MANIFEST_NAME}")
            ):
                raise RuntimeError("קובץ הבעלות מכיל נתיב לא תקין.")
        return owners

    def save_upload_owners(self, owners):
        manifest = self.repo_path / CHAT_FOLDER_NAME / OWNER_MANIFEST_NAME
        if manifest.parent.is_symlink() or manifest.is_symlink():
            raise OSError("תיקיית או קובץ הבעלות הם קישור סימבולי.")
        manifest.parent.mkdir(parents=True, exist_ok=True)
        temporary = manifest.with_name(manifest.name + ".tmp")
        if temporary.is_symlink():
            raise OSError("קובץ זמני של הבעלות הוא קישור סימבולי.")
        temporary.write_text(
            json.dumps(owners, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(manifest)

    @staticmethod
    def owner_for_path(relative_path, owners):
        relative = PurePosixPath(str(relative_path).replace("\\", "/"))
        if relative.is_absolute() or ".." in relative.parts:
            return None
        for count in range(len(relative.parts), 0, -1):
            key = PurePosixPath(*relative.parts[:count]).as_posix()
            if key in owners:
                return owners[key]
        return None

    @staticmethod
    def remove_owner_entries(relative_path, owners):
        prefix = PurePosixPath(relative_path).as_posix()
        for key in list(owners):
            if key == prefix or key.startswith(prefix + "/"):
                del owners[key]

    def guided_delete(self):
        if not self.check_repo():
            return
        if not self.tree.selection():
            messagebox.showinfo(
                "קודם בוחרים",
                "לחץ על קובץ או תיקייה שלך שברצונך למחוק.",
            )
            return
        path = self.selected_path()
        if path is None or not self.delete_item(confirm=True):
            return
        self.push(f"Delete {path.name}")

    def delete_all_uploads(self, parent=None):
        if not self.ensure_repo():
            return False
        username = self.require_current_user(parent)
        if not username:
            return False

        try:
            owners = self.load_upload_owners()
        except RuntimeError as error:
            messagebox.showerror("שגיאת בעלות", str(error), parent=parent)
            return False

        upload_roots = (
            self.repo_path / UPLOAD_FOLDER_NAME,
            self.repo_path / PROJECTS_FOLDER_NAME,
            self.repo_path / CHAT_FOLDER_NAME,
        )
        items = []
        for folder in upload_roots:
            if folder.is_symlink():
                messagebox.showerror(
                    "לא בטוח למחוק",
                    f"{folder.name} הוא קישור לתיקייה אחרת. לא נמחק דבר.",
                    parent=parent,
                )
                return False
            if not folder.is_dir():
                continue
            for item in folder.iterdir():
                if item.name in (".gitkeep", OWNER_MANIFEST_NAME):
                    continue
                relative = item.relative_to(self.repo_path).as_posix()
                if self.same_user(self.owner_for_path(relative, owners), username):
                    items.append((item, relative))

        if not items:
            messagebox.showinfo(
                "אין קבצים שלך",
                f"לא נמצאו העלאות בבעלות {username}.",
                parent=parent,
            )
            return False
        if not self.confirm_send(
            "אישור מחיקה ראשון",
            f"למחוק את {len(items)} הפריטים ששייכים ל-{username}?",
            parent=parent,
        ):
            return False
        if not self.confirm_send(
            "אישור מחיקה אחרון",
            "יימחקו רק הקבצים והתיקיות שלך בתוך files/, projects/ ו-chat/.\n"
            "העלאות של משתמשים אחרים ושאר ה-Repository יישארו.",
            parent=parent,
            send_label="מחק את שלי",
        ):
            self.status_text.set("המחיקה בוטלה.")
            return False

        errors = []
        deleted = []
        for item, relative in items:
            try:
                if item.is_symlink() or item.is_file():
                    item.unlink()
                elif item.is_dir():
                    shutil.rmtree(item)
                self.remove_owner_entries(relative, owners)
                deleted.append(relative)
            except OSError as error:
                errors.append(f"{item.name}: {error}")

        if deleted:
            try:
                self.save_upload_owners(owners)
            except OSError as error:
                errors.append(f"קובץ הבעלות: {error}")
                messagebox.showerror(
                    "קובץ הבעלות לא עודכן",
                    "הקבצים נמחקו מהמחשב אך הבעלות לא נשמרה; בדוק את הקובץ לפני שליחה.",
                    parent=parent,
                )
                return False
        for folder in upload_roots:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / ".gitkeep").touch(exist_ok=True)
        self.refresh()
        if errors:
            messagebox.showwarning("חלק מהקבצים לא נמחקו", "\n".join(errors), parent=parent)
        if deleted:
            self.push("Clear my uploads", parent=parent)
        return bool(deleted)

    def guided_delete_all_uploads(self):
        self.delete_all_uploads(parent=self.root)

    def open_chat(self):
        if not self.ensure_repo():
            return

        try:
            self.check_expired_uploads(schedule_next=False)
        except Exception as error:
            messagebox.showerror("לא הצלחתי לטעון את הצ׳אט", str(error))
            return

        window = tk.Toplevel(self.root)
        window.title("נתיב מהיר | צ׳אט הקבצים")
        window.geometry("760x700")
        window.minsize(620, 520)
        window.configure(bg=COLORS["background"])
        window.columnconfigure(0, weight=1)
        window.rowconfigure(2, weight=1)

        header = tk.Frame(window, bg=COLORS["navy"], height=78)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        tk.Label(
        header,
        text="צ׳אט קבצים",
        font=("Arial", 18, "bold"),
        fg="white",
        bg=COLORS["navy"],
        ).pack(anchor="e", padx=20, pady=(12, 0))
        tk.Label(
        header,
        text="הקבצים נשמרים ב-GitHub. בחר קובץ או תיקייה כדי להוריד.",
        font=("Arial", 10),
        fg="#C8D4E4",
        bg=COLORS["navy"],
        ).pack(anchor="e", padx=22, pady=(2, 8))

        filter_bar = tk.Frame(window, bg=COLORS["background"])
        filter_bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=18, pady=(10, 0))
        tk.Label(
            filter_bar,
            text="הצג:",
            font=("Arial", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["background"],
        ).pack(side="right", padx=(0, 8))
        filter_var = tk.StringVar(value="שלי")
        user_filter = ttk.Combobox(
            filter_bar,
            textvariable=filter_var,
            values=("שלי", "כולם"),
            state="readonly",
            width=22,
        )
        user_filter.pack(side="right")

        stream = tk.Canvas(
        window,
        bg=COLORS["background"],
        highlightthickness=0,
        yscrollincrement=24,
        )
        stream.grid(row=2, column=0, sticky="nsew", padx=(12, 0), pady=12)
        scrollbar = ttk.Scrollbar(window, orient="vertical", command=stream.yview)
        scrollbar.grid(row=2, column=1, sticky="ns", pady=12)
        stream.configure(yscrollcommand=scrollbar.set)
        messages = tk.Frame(stream, bg=COLORS["background"])
        message_window = stream.create_window((0, 0), window=messages, anchor="nw")
        messages.bind(
        "<Configure>",
        lambda event: stream.configure(scrollregion=stream.bbox("all")),
        )
        stream.bind(
        "<Configure>",
        lambda event: stream.itemconfigure(message_window, width=event.width),
        )

        footer = tk.Frame(window, bg=COLORS["background"])
        footer.grid(row=3, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 14))
        footer.columnconfigure(0, weight=1)

        def refresh_messages():
            try:
                self.check_expired_uploads(schedule_next=False)
                render_messages()
            except Exception as error:
                messagebox.showerror("לא הצלחתי לרענן", str(error), parent=window)

        def upload_to_chat(kind):
            if kind == "files":
                selected = filedialog.askopenfilenames(
                    parent=window, title="בחר קבצים להעלאה"
                )
            else:
                folder = filedialog.askdirectory(
                    parent=window, title="בחר תיקייה להעלאה"
                )
                selected = [folder] if folder else []
            if not selected:
                return

            names = ", ".join(Path(item).name for item in selected[:3])
            if not self.confirm_send(
                "לשלוח ל-GitHub?",
                f"בחרת: {names}\nלשלוח עכשיו?",
                parent=window,
            ):
                return
            if self.ensure_repo() and self.copy_paths(selected, chat_mode=True):
                self.push(f"Upload {names}")
                render_messages()

        def render_messages():
            for child in messages.winfo_children():
                child.destroy()

            try:
                items = self.chat_items()
            except RuntimeError as error:
                messagebox.showerror("שגיאת בעלות", str(error), parent=window)
                return

            current_username = self.current_user_name()
            usernames = sorted(
                {
                    owner
                    for _, _, _, owner in items
                    if owner and not self.same_user(owner, current_username)
                }
            )
            filter_options = ["שלי", "כולם"] + [
                f"משתמש: {username}" for username in usernames
            ]
            user_filter.configure(values=filter_options)
            if filter_var.get() not in filter_options:
                filter_var.set("שלי")

            selected_filter = filter_var.get()
            if selected_filter == "שלי":
                items = [
                    item for item in items
                    if self.same_user(item[3], current_username)
                ]
            elif selected_filter.startswith("משתמש: "):
                selected_user = selected_filter.removeprefix("משתמש: ")
                items = [
                    item for item in items
                    if self.same_user(item[3], selected_user)
                ]

            if not items:
                tk.Label(
                    messages,
                    text="אין פריטים להצגה.\nאפשר לבחור „כולם” או להעלות קובץ/תיקייה.",
                    font=("Arial", 12),
                    fg=COLORS["muted"],
                    bg=COLORS["background"],
                    justify="center",
                    pady=40,
                ).pack(fill="x")
                return

            for timestamp, relative_path, is_folder, owner in items:
                card = tk.Frame(
                    messages,
                    bg=COLORS["surface"],
                    highlightbackground=COLORS["border"],
                    highlightthickness=1,
                )
                card.pack(fill="x", padx=10, pady=5)
                details = tk.Frame(card, bg=COLORS["surface"])
                details.pack(side="right", fill="x", expand=True, padx=12, pady=9)
                kind_label = "תיקייה" if is_folder else "קובץ"
                tk.Label(
                    details,
                    text=f"{kind_label}: {Path(relative_path).name}",
                    font=("Arial", 11, "bold"),
                    fg=COLORS["text"],
                    bg=COLORS["surface"],
                    anchor="e",
                ).pack(anchor="e")
                sent_at = datetime.fromtimestamp(timestamp).strftime("%d/%m/%Y %H:%M")
                tk.Label(
                    details,
                    text=f"{relative_path}   •   {sent_at}",
                    font=("Arial", 9),
                    fg=COLORS["muted"],
                    bg=COLORS["surface"],
                    anchor="e",
                ).pack(anchor="e")
                tk.Label(
                    details,
                    text=f"משתמש: {owner or 'לא ידוע'}",
                    font=("Arial", 9),
                    fg=COLORS["muted"],
                    bg=COLORS["surface"],
                    anchor="e",
                ).pack(anchor="e")
                self.make_button(
                    card,
                    "הורד",
                    lambda path=relative_path, folder=is_folder: self.download_chat_item(
                        path, folder, window
                    ),
                    COLORS["blue"],
                    "white",
                ).pack(side="left", padx=12, pady=10)
                if self.same_user(owner, self.current_user_name()):
                    self.make_button(
                        card,
                        "מחק",
                        lambda path=relative_path, folder=is_folder: self.delete_chat_item(
                            path, folder, window, render_messages
                        ),
                        "#FFE3E3",
                        "#9E2525",
                    ).pack(side="left", padx=(0, 8), pady=10)

        def delete_all_from_chat():
            if self.delete_all_uploads(parent=window):
                render_messages()

        render_messages()
        self.make_button(
            footer, "העלה קובץ", lambda: upload_to_chat("files"), "#DDF5EA", "#176B4D"
        ).grid(row=0, column=3, padx=4)
        self.make_button(
            footer, "העלה תיקייה", lambda: upload_to_chat("folder"), "#E8EEFA", COLORS["text"]
        ).grid(row=0, column=2, padx=4)
        self.make_button(
            footer, "רענן", refresh_messages, "#E8EEFA", COLORS["text"]
        ).grid(row=0, column=1, padx=4)
        self.make_button(
            footer, "מחק את הקבצים שלי", delete_all_from_chat, "#FFE3E3", "#9E2525"
        ).grid(row=0, column=0, sticky="w", padx=4)
        user_filter.bind("<<ComboboxSelected>>", lambda event: render_messages())

    def delete_chat_item(self, relative_path, is_folder, parent, on_deleted=None):
        username = self.require_current_user(parent)
        if not username:
            return
        try:
            owners = self.load_upload_owners()
        except RuntimeError as error:
            messagebox.showerror("שגיאת בעלות", str(error), parent=parent)
            return
        if not self.same_user(self.owner_for_path(relative_path, owners), username):
            messagebox.showerror(
                "אין הרשאת מחיקה",
                "אפשר למחוק רק פריטים שהועלו תחת שם המשתמש שלך.",
                parent=parent,
            )
            return

        source = self.safe_upload_path(relative_path)
        if source is None or not source.exists():
            messagebox.showerror("הפריט לא נמצא", "רענן את הצ׳אט ונסה שוב.", parent=parent)
            return
        kind = "התיקייה" if is_folder else "הקובץ"
        if not self.confirm_send(
            "אישור מחיקה",
            f"למחוק את {kind} „{source.name}” שלך?",
            parent=parent,
            send_label="מחק",
        ):
            return

        try:
            if source.is_dir():
                shutil.rmtree(source)
            else:
                source.unlink()
            self.remove_owner_entries(relative_path, owners)
            self.save_upload_owners(owners)
        except OSError as error:
            messagebox.showerror("לא הצלחתי למחוק", str(error), parent=parent)
            return

        self.refresh()
        self.push(f"Delete {source.name}", parent=parent)
        if on_deleted:
            on_deleted()

    def download_chat_item(self, relative_path, is_folder, parent):
        source = self.repo_path / Path(relative_path)
        if not source.exists():
            messagebox.showerror("הקובץ לא נמצא", "רענן את הצ׳אט ונסה שוב.", parent=parent)
            return

        try:
            if is_folder:
                destination_parent = filedialog.askdirectory(
                    parent=parent,
                    title="איפה לשמור את התיקייה?",
                )
                if not destination_parent:
                    return
                destination_parent = Path(destination_parent).resolve()
                source_path = source.resolve()
                if source_path == destination_parent or source_path in destination_parent.parents:
                    messagebox.showerror("בחר מקום אחר", "אי אפשר לשמור תיקייה בתוך עצמה.", parent=parent)
                    return
                destination = destination_parent / source.name
                suffix = 2
                while destination.exists():
                    destination = destination_parent / f"{source.name} ({suffix})"
                    suffix += 1
                shutil.copytree(source, destination)
                messagebox.showinfo("הורד", "התיקייה נשמרה במחשב.", parent=parent)
            else:
                destination = filedialog.asksaveasfilename(
                    parent=parent,
                    title="איפה לשמור את הקובץ?",
                    initialfile=source.name,
                )
                if not destination:
                    return
                if Path(destination).resolve() == source.resolve():
                    messagebox.showinfo("כבר במחשב", "הקובץ כבר נמצא במקום שבחרת.", parent=parent)
                    return
                shutil.copy2(source, destination)
                messagebox.showinfo("הורד", "הקובץ נשמר במחשב.", parent=parent)
        except (OSError, shutil.Error) as error:
            messagebox.showerror("לא הצלחתי להוריד", str(error), parent=parent)

    def chat_items(self):
        items = []
        owners = self.load_upload_owners()
        allowed_roots = (
            self.repo_path / UPLOAD_FOLDER_NAME,
            self.repo_path / PROJECTS_FOLDER_NAME,
            self.repo_path / CHAT_FOLDER_NAME,
        )

        def add_item(path):
            if path.is_symlink() or path.name in (
                ".gitkeep",
                OWNER_MANIFEST_NAME,
                OWNER_MANIFEST_NAME + ".tmp",
            ):
                return
            try:
                relative_path = path.relative_to(self.repo_path).as_posix()
                timestamp = int(path.stat().st_mtime)
                is_folder = path.is_dir()
                owner = self.owner_for_path(relative_path, owners)
                items.append((timestamp, relative_path, is_folder, owner))
                if is_folder:
                    for child in sorted(path.iterdir(), key=lambda item: item.name.lower()):
                        add_item(child)
            except OSError:
                return

        for folder in allowed_roots:
            if folder.is_symlink() or not folder.is_dir():
                continue
            for child in sorted(folder.iterdir(), key=lambda item: item.name.lower()):
                add_item(child)

        return sorted(items, reverse=True)

    def upload_history(self, since=None):
        args = ["-c", "core.quotepath=false", "log"]
        if since:
            args.append(f"--since={since}")
        args.extend(
            [
                "--format=%ct",
                "--name-only",
                "--",
                UPLOAD_FOLDER_NAME,
                PROJECTS_FOLDER_NAME,
                CHAT_FOLDER_NAME,
            ]
        )
        output = self.run_git(*args)
        latest_by_path = {}

        for block in output.split("\n\n"):
            lines = block.strip().splitlines()
            if len(lines) < 2:
                continue
            try:
                timestamp = int(lines[0])
            except ValueError:
                continue

            for name in lines[1:]:
                relative_path = name.replace("\\", "/")
                if relative_path.startswith(
                    (
                        f"{UPLOAD_FOLDER_NAME}/",
                        f"{PROJECTS_FOLDER_NAME}/",
                        f"{CHAT_FOLDER_NAME}/",
                    )
                ) and relative_path not in (
                    f"{CHAT_FOLDER_NAME}/{OWNER_MANIFEST_NAME}",
                    f"{CHAT_FOLDER_NAME}/{OWNER_MANIFEST_NAME}.tmp",
                ):
                    latest_by_path[relative_path] = max(
                        timestamp,
                        latest_by_path.get(relative_path, 0),
                    )

        return latest_by_path

    def check_expired_uploads(self, schedule_next=True):
        if schedule_next:
            self.root.after(24 * 60 * 60 * 1000, self.check_expired_uploads)
        if self.expiration_check_running:
            return

        self.expiration_check_running = True
        try:
            candidate = self.repository_location()
            if not (candidate / ".git").exists():
                return
            self.repo_path = candidate
            self.run_git("pull", "--ff-only")

            cutoff = int(datetime.now().timestamp()) - 7 * 24 * 60 * 60
            root = self.repo_path.resolve()
            expired = []
            for relative_path, timestamp in self.upload_history().items():
                if timestamp >= cutoff or relative_path in (
                    f"{UPLOAD_FOLDER_NAME}/.gitkeep",
                    f"{CHAT_FOLDER_NAME}/.gitkeep",
                ):
                    continue
                relative = Path(relative_path)
                if relative.is_absolute() or ".." in relative.parts:
                    continue
                source = self.repo_path / relative
                if root not in source.resolve().parents:
                    continue
                if source.is_file() or source.is_symlink():
                    expired.append(relative_path)

            if not expired:
                return

            shown_names = "\n".join(expired[:8])
            if len(expired) > 8:
                shown_names += f"\nועוד {len(expired) - 8} פריטים"
            if not self.confirm_send(
                "קבצים ישנים משבוע",
                f"נמצאו {len(expired)} פריטים ישנים.\n"
                "לשלוח מחיקה ל-GitHub? ההיסטוריה הישנה תישאר.\n\n"
                f"{shown_names}",
            ):
                return

            errors = []
            for relative_path in expired:
                relative = Path(relative_path)
                source = self.repo_path / relative
                try:
                    if source.is_symlink() or source.is_file():
                        source.unlink()
                except OSError as error:
                    errors.append(f"{relative_path}: {error}")

            for projects_root in (
                self.repo_path / PROJECTS_FOLDER_NAME,
                self.repo_path / CHAT_FOLDER_NAME,
            ):
                if not projects_root.is_dir() or projects_root.is_symlink():
                    continue
                folders = sorted(
                    (
                        path for path in projects_root.rglob("*")
                        if path.is_dir() and not path.is_symlink()
                    ),
                    key=lambda path: len(path.parts),
                    reverse=True,
                )
                for folder in folders:
                    try:
                        if not any(folder.iterdir()):
                            folder.rmdir()
                    except OSError as error:
                        errors.append(f"{folder.name}: {error}")

            files_root = self.repo_path / UPLOAD_FOLDER_NAME
            if files_root.is_dir() and not (files_root / ".gitkeep").exists():
                (files_root / ".gitkeep").touch()
            self.refresh()
            if errors:
                messagebox.showwarning("חלק מהקבצים לא נמחקו", "\n".join(errors))
            self.push("Remove uploads older than 7 days")
        except Exception as error:
            self.status_text.set("לא הצלחתי לבדוק קבצים שפג תוקפם.")
            messagebox.showerror("בדיקת קבצים ישנים נכשלה", str(error))
        finally:
            self.expiration_check_running = False

    def confirm_send(self, title, message, parent=None, send_label="שלח"):
        parent = parent or self.root
        dialog = tk.Toplevel(parent)
        dialog.title(title)
        dialog.configure(bg=COLORS["surface"])
        dialog.resizable(False, False)
        dialog.transient(parent)
        dialog.grab_set()

        result = {"send": False}
        tk.Label(
            dialog,
            text=message,
            font=("Arial", 12),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            justify="center",
            wraplength=420,
            padx=24,
            pady=22,
        ).pack(fill="x")
        buttons = tk.Frame(dialog, bg=COLORS["surface"])
        buttons.pack(fill="x", padx=20, pady=(0, 18))

        def finish(send):
            result["send"] = send
            dialog.destroy()

        self.make_button(
            buttons, send_label, lambda: finish(True), COLORS["blue"], "white", width=12
        ).pack(side="right", padx=(8, 0))
        self.make_button(
            buttons, "בטל", lambda: finish(False), "#E8EEFA", COLORS["text"], width=12
        ).pack(side="right")
        dialog.protocol("WM_DELETE_WINDOW", lambda: finish(False))
        dialog.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - dialog.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")
        dialog.wait_window()
        return result["send"]

    def check_repo(self):
        if not self.repo_path:
            messagebox.showwarning(
                "שגיאה",
                "יש לבחור Repository תחילה"
            )
            return False
        return True

    def refresh(self):
        self.tree.delete(*self.tree.get_children())

        if not self.repo_path:
            return

        def insert_items(parent, folder):
            for path in sorted(folder.iterdir()):
                if path.name in (".git", OWNER_MANIFEST_NAME, OWNER_MANIFEST_NAME + ".tmp"):
                    continue

                if path.is_symlink():
                    continue

                node = self.tree.insert(
                    parent,
                    "end",
                    text=path.name,
                    values=(str(path),)
                )

                if path.is_dir():
                    insert_items(node, path)

        insert_items("", self.repo_path)

        self.status_text.set("מוכן! בחר קובץ או תיקייה לשליחה.")

    def selected_path(self):
        selected = self.tree.selection()

        if not selected:
            return self.repo_path

        item = selected[0]
        values = self.tree.item(item, "values")

        if values:
            return Path(values[0])

        return self.repo_path

    def copy_paths(self, paths, chat_mode=False):
        username = self.require_current_user()
        if not username:
            return False
        try:
            owners = self.load_upload_owners()
        except RuntimeError as error:
            messagebox.showerror("שגיאת בעלות", str(error))
            return False

        copied = 0
        errors = []
        copied_paths = []

        for item in paths:
            source = Path(item).resolve()
            folder_name = (
                CHAT_FOLDER_NAME
                if chat_mode
                else (PROJECTS_FOLDER_NAME if source.is_dir() else UPLOAD_FOLDER_NAME)
            )
            destination_folder = self.repo_path / folder_name
            destination_folder.mkdir(parents=True, exist_ok=True)
            destination = destination_folder / source.name
            duplicate_number = 2
            while destination.exists():
                if source.is_file():
                    destination = destination_folder / (
                        f"{source.stem} ({duplicate_number}){source.suffix}"
                    )
                else:
                    destination = destination_folder / f"{source.name} ({duplicate_number})"
                duplicate_number += 1
            destination = destination.resolve()

            if source == destination or source in destination.parents:
                errors.append(f"{source.name}: אי אפשר להעתיק תיקייה לתוך עצמה")
                continue

            try:
                if source.is_dir():
                    shutil.copytree(
                        source,
                        destination,
                        ignore=shutil.ignore_patterns(
                            ".git",
                            ".env",
                            ".venv",
                            "venv",
                            "__pycache__",
                        ),
                    )
                    if not any(destination.iterdir()):
                        (destination / ".gitkeep").touch()
                elif source.is_file():
                    shutil.copy2(source, destination)
                else:
                    errors.append(f"{source.name}: לא נמצא קובץ או תיקייה")
                    continue
                relative_destination = destination.relative_to(self.repo_path).as_posix()
                owners[relative_destination] = username
                copied_paths.append(destination)
                copied += 1
            except OSError as error:
                errors.append(f"{source.name}: {error}")

        if copied:
            try:
                self.save_upload_owners(owners)
            except OSError as error:
                rollback_errors = []
                for destination in copied_paths:
                    try:
                        if destination.is_dir():
                            shutil.rmtree(destination)
                        elif destination.exists():
                            destination.unlink()
                    except OSError as rollback_error:
                        rollback_errors.append(f"{destination.name}: {rollback_error}")
                messagebox.showerror(
                    "לא נשמרה בעלות ההעלאה",
                    f"הקבצים לא יישלחו בלי רישום בעלות: {error}"
                    + (
                        "\nלא הצלחתי להסיר את כל הקבצים שהועתקו:\n"
                        + "\n".join(rollback_errors)
                        if rollback_errors
                        else ""
                    ),
                )
                return False

        self.refresh()
        if errors:
            messagebox.showwarning("חלק מהפריטים לא נוספו", "\n".join(errors))
        elif copied:
            self.status_text.set(f"נוספו {copied} פריטים. מוכן לשלב הבא.")
        return copied > 0

    def delete_item(self, confirm=True):
        if not self.check_repo():
            return False

        selected = self.tree.selection()

        if not selected:
            messagebox.showwarning(
                "שגיאה",
                "בחר קובץ או תיקייה"
            )
            return False

        path = self.selected_path()
        if path is None:
            return False
        relative = self.relative_upload_path(path)
        username = self.require_current_user()
        if not relative or not username:
            messagebox.showerror(
                "אין הרשאת מחיקה",
                "אפשר למחוק רק קבצים ותיקיות שהועלו לאזורי ההעלאה.",
            )
            return False
        try:
            owners = self.load_upload_owners()
        except RuntimeError as error:
            messagebox.showerror("שגיאת בעלות", str(error))
            return False
        if not self.same_user(self.owner_for_path(relative, owners), username):
            messagebox.showerror(
                "אין הרשאת מחיקה",
                "אפשר למחוק רק קבצים ותיקיות שבבעלותך.",
            )
            return False

        if confirm and not messagebox.askyesno("אישור מחיקה", f"למחוק את {path.name}?"):
            return False

        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            self.remove_owner_entries(relative, owners)
            self.save_upload_owners(owners)
        except OSError as error:
            messagebox.showerror("לא הצלחתי למחוק", str(error))
            return False

        self.refresh()
        return True

    def open_item(self, event):
        import os

        path = self.selected_path()

        if path is not None and path.is_file():
            os.startfile(str(path))

    def push(self, commit_message, parent=None):
        if not self.check_repo():
            return
        if self.upload_in_progress:
            messagebox.showinfo(
                "העלאה בתהליך",
                "האוטובוס כבר בדרך. חכה לסיום ההעברה לפני העלאה נוספת.",
                parent=parent,
            )
            return

        self.upload_in_progress = True
        self.status_text.set("האוטובוס מטעין נתונים בדרך ל-GitHub...")
        owner = parent or self.root
        loading = tk.Toplevel(owner)
        loading.title("נתיב מהיר | טוענים נתונים")
        loading.configure(bg=COLORS["surface"])
        loading.resizable(False, False)
        loading.transient(owner)
        loading.grab_set()

        tk.Label(
            loading,
            text="האוטובוס מטעין את הנתונים",
            font=("Arial", 16, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
        ).pack(padx=28, pady=(22, 4))
        tk.Label(
            loading,
            text="נהנים מהדרך — הקבצים כבר בדרך",
            font=("Arial", 10),
            fg=COLORS["muted"],
            bg=COLORS["surface"],
        ).pack(padx=28, pady=(0, 12))

        animation = tk.Canvas(
            loading,
            width=390,
            height=82,
            bg=COLORS["surface"],
            highlightthickness=0,
        )
        animation.pack(padx=22)
        animation.create_text(
            72, 39, text="🚌", font=("Segoe UI Emoji", 38), fill=COLORS["blue"]
        )
        animation.create_text(
            157, 38, text="⚡", font=("Segoe UI Emoji", 22), fill="#E9A72F"
        )
        animation.create_rectangle(190, 25, 365, 53, outline=COLORS["border"], width=2)
        animation.create_rectangle(365, 32, 373, 46, fill=COLORS["border"], outline="")
        charge_segments = []
        for segment in range(7):
            x1 = 196 + segment * 23
            charge_segments.append(
                animation.create_rectangle(
                    x1, 30, x1 + 17, 48, fill=COLORS["border"], outline=""
                )
            )
        tk.Label(
            loading,
            text="מעבירים קבצים בבטחה...",
            font=("Arial", 10),
            fg=COLORS["muted"],
            bg=COLORS["surface"],
        ).pack(pady=(4, 18))
        loading.protocol("WM_DELETE_WINDOW", lambda: None)
        loading.update_idletasks()
        x = owner.winfo_rootx() + (owner.winfo_width() - loading.winfo_width()) // 2
        y = owner.winfo_rooty() + (owner.winfo_height() - loading.winfo_height()) // 2
        loading.geometry(f"+{x}+{y}")

        results = queue.Queue()
        animation_state = {"frame": 0}

        def animate_charge():
            if not loading.winfo_exists():
                return
            frame = animation_state["frame"]
            active_count = frame % (len(charge_segments) + 1)
            for index, segment_id in enumerate(charge_segments):
                animation.itemconfigure(
                    segment_id,
                    fill="#4EC9F5" if index < active_count else COLORS["border"],
                )
            animation_state["frame"] = frame + 1
            loading.after(180, animate_charge)

        def upload_in_background():
            try:
                self.run_git("add", "-A")
                staged = self.run_git("diff", "--cached", "--name-only")
                if not staged.strip():
                    results.put(("no_changes", ""))
                    return

                branch = self.run_git("branch", "--show-current").strip()
                if not branch:
                    raise RuntimeError("לא נמצאה branch להעלאה ב-Repository הזה.")
                self.run_git("commit", "-m", commit_message)
                self.run_git("push", "--set-upstream", "origin", branch)
                results.put(("success", ""))
            except Exception as error:
                results.put(("error", str(error)))

        def check_upload_result():
            try:
                result, details = results.get_nowait()
            except queue.Empty:
                loading.after(120, check_upload_result)
                return

            self.upload_in_progress = False
            loading.destroy()
            if result == "success":
                self.status_text.set("הקבצים שלך נמצאים עכשיו ב-GitHub!")
                self.refresh()
                messagebox.showinfo(
                    "הצלחה",
                    "הקבצים שלך נמצאים עכשיו ב-GitHub!",
                    parent=owner,
                )
            elif result == "no_changes":
                messagebox.showinfo("מידע", "אין שינויים להעלות", parent=owner)
            else:
                self.status_text.set(
                    "ההעלאה לא הצליחה. בדוק חיבור לאינטרנט והרשאות GitHub."
                )
                messagebox.showerror("שגיאה", details, parent=owner)

        animate_charge()
        threading.Thread(target=upload_in_background, daemon=True).start()
        loading.after(120, check_upload_result)


if __name__ == "__main__":
    root = tk.Tk()
    app = GitHubManager(root)
    root.mainloop()