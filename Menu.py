import ipaddress
import sys
import threading
from tkinter import filedialog

import customtkinter as ctk
from obsws_python import ReqClient

from Args import check_args
from General import *
from Logging import *

APP_NAME = "MCSRRecordingTool"
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")
REQUIRED_SETTINGS = {"username", "mc_path", "video_path", "obs_port", "obs_server","obs_pass"}


config_dir = Path(user_config_dir(APP_NAME))
settings_file = config_dir / "settings.json"

logging_enabled = False
try:
    with settings_file.open("r", encoding="utf-8") as f:
        settings = json.load(f)
    if settings["enable_logging"] == "Yes":
        logging_enabled = True
    else:
        logging_enabled = False
    delete_old_logs()
    create_logfile(logging_enabled)
except:
    logging_enabled = False


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.obs = None
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.title("MCSR Ranked Recording Tool")
        self.settings = {}
        self.geometry("520x420")
        self.watcher_running = False
        self.obs_recording = False
        self.resizable(True, True)
        self.first_line_detected = False
        self.ready_to_start = False
        self.launch_date = datetime.date.today()


        threading.Thread(
            target=self.watch_log,
            daemon=True,
        ).start()

        # container
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)

        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        # pages
        self.pages = {}
        self.pages["menu"] = MainMenu(self.container, self)
        self.pages["settings"] = SettingsPage(self.container, self)


        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")

        self.show_page("menu")
        self.iconbitmap(self.resource_path("Icon.ico"))


    def resource_path(self, filename):
        base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_path, filename)

    def show_page(self, name):
        if name == "settings":
            write_to_logfile(logging_enabled, "show_page() Showing Settings")
            self.geometry("700x900")
            #self.configure(width=500, height=900)
            self.watcher_running = False
            self.stop_recording(2)
            #print(self.watcher_running)
            #print(self.watcher_running)
        else:
            write_to_logfile(logging_enabled, "show_page() Showing MainMenu")
            #self.minsize(450, 300)
            self.geometry("550x400")
            #self.configure(width=450, height=300)
        self.pages[name].tkraise()

    def on_close(self):
        # stop any running state safely
        self.watcher_running = False
        self.stop_recording(2)
        write_to_logfile(logging_enabled, "on_close() Closing Application, stopped recording and disabled the watcher")
        #print("Closing app safely...")

        # destroy everything properly
        self.destroy()

    def watch_log(self):
        seed_change_flag = 0
        write_to_logfile(logging_enabled, "watch_log() starting to watch log")

        ## Sanity check for settings as well as latest.log directory before starting the loop.

        while not self.ready_to_start:
            settings = load_settings()
            try:
                missing = settings_validation(REQUIRED_SETTINGS)
                if missing:
                    write_to_logfile(logging_enabled, "watch_log() Missing Settings detected " + str({missing}))
                    raise ValueError(f"missing settings: {missing}")
                else:
                    self.ready_to_start = True

            except:
                write_to_logfile(logging_enabled, "watch_log() ERROR Settings not found trying again in 2 seconds")
                time.sleep(2)
                continue

            write_to_logfile(logging_enabled, "watch_log() Settings found starting watcher")

            while self.ready_to_start:
                increment = 0

                try:

                    log_path = os.path.join(settings["mc_path"], "latest.log")

                    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                        write_to_logfile(logging_enabled, "watch_log() Found Minecraft log at " + log_path)
                        # Ignore existing contents
                        f.seek(0, 2)
                        #print("log file found")

                        while True:
                            if datetime.date.today() != self.launch_date:
                                self.first_line_detected = False
                                self.launch_date = datetime.date.today()
                            #print("loopy")
                            # print(seed_change_flag)
                            line = f.readline()
                            #write_to_logfile(logging_enabled, "watch_log() Reading Line" + line)
                            if not line:
                                time.sleep(0.25)
                                write_to_logfile(logging_enabled, "watch_log() Sleeping")
                                #print("sleeping")

                                if not self.first_line_detected:
                                    increment += 1
                                    if increment >= 4:
                                        write_to_logfile(logging_enabled,
                                                         "watch_log() No Lines Detected Reopening Logfile")
                                        break
                                continue
                            else:
                                if not self.first_line_detected:
                                    self.first_line_detected = True
                                    write_to_logfile(logging_enabled, "watch_log() Detected First Line, Set First Line Detected To True")

                            # Watcher disabled?
                            if not self.watcher_running:
                                write_to_logfile(logging_enabled, "watch_log() Watcher Disabled")
                                #print("watcher not running")
                                continue
                            line = line.strip()

                            record_status = read_log_line(line)
                            #print(record_status)

                            if record_status == 3:
                                seed_change_flag = 1

                            if record_status == 1:
                                self.start_recording()

                            elif record_status == 2:
                                self.stop_recording(seed_change_flag)
                                seed_change_flag = 0
                except:
                    write_to_logfile(logging_enabled, "watch_log() ERROR latest.log not found, sleeping for 2 second before retrying")
                    #print("latest.log not found, sleeping for 1 second before retrying")
                    time.sleep(2)
                    continue


       # except:
       #     print("Log file not found.")
       #     pass


    def connect_obs(self):
        write_to_logfile(logging_enabled, "connect_obs() Connecting to OBS")
        try:
            if self.obs is None:
                settings = load_settings()
                local_obs_host = settings["obs_server"]
                local_obs_port = settings["obs_port"]
                local_obs_password = settings["obs_pass"]

                local_obs_host = format_obs_host(local_obs_host)
                write_to_logfile(logging_enabled, "connect_obs() connecting to OBS at " + local_obs_host  + ":" + local_obs_port)

                self.obs = ReqClient(
                    host=local_obs_host,
                    port=local_obs_port,
                    password=local_obs_password,
                )
                # print("Connected to OBS")
                # print(self.obs)
            write_to_logfile(logging_enabled, "connect_obs() Connected to OBS")
        except:
            write_to_logfile(logging_enabled, "connect_obs() ERROR Failed to connect to OBS")

        

    def start_recording(self):
        try:
            if self.obs is None:
                self.connect_obs()
                #write_to_logfile(logging_enabled, "OBS Connected")
            if not self.obs_recording:
                self.obs.start_record()
                self.obs_recording = True
                write_to_logfile(logging_enabled,"Started Recording")
                #print("Recording started")
        except:
            write_to_logfile(logging_enabled, "start_recording() ERROR Failed to start recording OBS")

    def stop_recording(self, seed_change_flag):
        try:
            if self.obs_recording:
                self.obs.stop_record()
                self.obs_recording = False
                #print("Recording stopped")
                self.disconnect_obs()
                write_to_logfile(logging_enabled, "stop_recording() Stopped Recording")
                rename_latest_recording(seed_change_flag)
        except:
            write_to_logfile(logging_enabled, "stop_recording() ERROR Failed to stop recording OBS")

    def disconnect_obs(self):
        try:
            if self.obs is not None:
                self.obs.disconnect()

                self.obs = None
                #print("Disconnected from OBS")
                #print(self.obs)
                write_to_logfile(logging_enabled,"disconnect_obs() Disconnected OBS")
        except:
            write_to_logfile(logging_enabled, "disconnect_obs() ERROR Failed to disconnect OBS")

'''
MAIN MENU SCREEN 

CONTAINS START/STOP BUTTON

ALSO CONTAINS SETTING BUTTON
'''


class MainMenu(ctk.CTkFrame):
    def __init__(self, parent, app):
        write_to_logfile(logging_enabled, "Menu load, Loading MainMenu")
        checked_args = False
        super().__init__(parent)
        self.app = app

        general_frame2 = ctk.CTkFrame(self)
        general_frame2.pack(
            fill="x",
            padx=20,
            pady=10
        )


        ctk.CTkLabel(
            general_frame2,
            text="MCSR Ranked Recording Tool",
            font=ctk.CTkFont(size=26, weight="bold")
        ).pack(pady=(60, 30))

        # START BUTTON
        self.start_btn = ctk.CTkButton(
            general_frame2,
            fg_color="#c84d44",
            hover_color="#9c3d37",
            # #349136FF for green #276A28FF for green hover
            width=300,
            height=70,
            font=ctk.CTkFont(size=28, weight="bold"),
            text="Start",
            command=self.toggle_watcher

        )
        self.start_btn.pack(pady=20)

        # SETTINGS BUTTON

        ctk.CTkButton(
            general_frame2,
            fg_color="#136462",
            hover_color="#0b3a39",
            width=150,
            height=50,
            text="Settings",
            command=self.settings_nav,
        ).pack(pady=20)

        self.info_label = ctk.CTkLabel(
            general_frame2,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            #wraplength=400,
        )
        self.info_label.pack(pady=20)

        if check_args() and not checked_args:
            write_to_logfile(logging_enabled, "menu load, initiating autostart")
            self.toggle_watcher()
            self.checked_args = True


    def settings_nav(self):
        if self.app.watcher_running:
            self.toggle_watcher()
            app.stop_recording(2)
            self.info_label.configure(text="")
        app.show_page("settings")

    def toggle_watcher(self):
        settings = load_settings()
        self.app.watcher_running = not self.app.watcher_running

        check_obs = settings_validation({"obs_auto_open"})
        #print("obs_auto_open", check_obs)
        check_ninja = settings_validation({"ninja_auto_open"})
        #print("check_ninja", check_ninja)
        if not check_obs and "Yes" in str(settings["obs_auto_open"]) and self.app.watcher_running:
            if not obs_is_running():
                subprocess.Popen(settings["obs_path"], shell=True)

        if not check_ninja and "Yes" in str(settings["ninja_auto_open"]) and self.app.watcher_running:
            if not ninja_is_running():
                subprocess.Popen(settings["ninja_path"], shell=True)

        if not self.app.watcher_running:
            app.stop_recording(2)

        try:
            missing = settings_validation(REQUIRED_SETTINGS)
            #print(missing)
            if not missing:
                if self.app.watcher_running:
                    self.start_btn.configure(text="Stop", fg_color="#44a334",hover_color="#307224")
                    write_to_logfile(logging_enabled, "toggle_watcher() starting watcher")
                else:
                    self.start_btn.configure(text="Start", fg_color="#c84d44",hover_color="#9c3d37")
                    write_to_logfile(logging_enabled, "toggle_watcher() stopping watcher")
                self.info_label.configure(text="")
            else:
                self.info_label.configure(text="missing settings"+str(missing))
                write_to_logfile(logging_enabled, "toggle_watcher() missing settings"+str(missing))

        except:
            missing = settings_validation(REQUIRED_SETTINGS)
            self.app.watcher_running = not self.app.watcher_running
            self.info_label.configure(text="missing settings"+str(missing))
            write_to_logfile(logging_enabled, "toggle_watcher() ERROR missing settings" + str(missing))


"""
SETTINGS PAGE
"""

class SettingsPage(ctk.CTkFrame):
    def __init__(self, parent, app):
        write_to_logfile(logging_enabled, "Menu load, Loading Settings")
        super().__init__(parent)
        self.app = app
        # =========================
        # GENERAL SETTINGS
        # =========================

        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.pack(fill="both", expand=True, padx=0, pady=0)

        general_frame = ctk.CTkFrame(self.scroll_frame)
        general_frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            general_frame,
            text="General Settings",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=10)

        general_table = ctk.CTkFrame(
            general_frame,
            fg_color="transparent"
        )
        general_table.pack(
            fill="x",
            padx=15,
            pady=(0, 15)
        )

        general_table.grid_columnconfigure(1, weight=1)
        general_table.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(
            general_table,
            text="Username:"
        ).grid(
            row=0,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )


        self.username_entry = ctk.CTkEntry(
            general_table,
        )
        self.username_entry.grid(
            row=0,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        ctk.CTkLabel(
            general_table,
            text="Minecraft Log Directory:"
        ).grid(
            row=1,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.mc_path_entry = ctk.CTkEntry(
            general_table
        )

        self.mc_path_entry.grid(
            row=1,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        ctk.CTkButton(
            general_table,
            width=70,
            fg_color="#c84d44",
            hover_color="#9c3d37",
            text="Select",
            command=self.pick_dir

        ).grid(
            row=1,
            column=2,
            padx=10,
            pady=5,
        )

        ctk.CTkLabel(
            general_table,
            text="Video Sorting"
        ).grid(
            row=2,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.mode_dropdown = ctk.CTkOptionMenu(
            general_table,
            values=["No Sorting", "By Date and Completion Status"]
        )

        self.mode_dropdown.grid(
            row=2,
            column=1,
            padx=10,
            pady=5,
            sticky="w"
        )

        # =========================
        # RECORDING SETTINGS
        # =========================

        recording_frame = ctk.CTkFrame(self.scroll_frame)
        recording_frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            recording_frame,
            text="OBS Settings",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=10)

        recording_table = ctk.CTkFrame(
            recording_frame,
            fg_color="transparent"
        )
        recording_table.pack(
            fill="x",
            padx=15,
            pady=(0, 15)
        )

        recording_table.grid_columnconfigure(1, weight=1)
        recording_table.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(
            recording_table,
            text="Video Output Directory:"
        ).grid(
            row=0,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.video_path_entry = ctk.CTkEntry(
            recording_table
        )

        self.video_path_entry.grid(
            row=0,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )
        ctk.CTkButton(
            recording_table,
            width=70,
            fg_color="#c84d44",
            hover_color="#9c3d37",
            text="Select",
            command=self.pick_recording_dir

        ).grid(
            row=0,
            column=2,
            padx=10,
            pady=5,
        )

        ctk.CTkLabel(
            recording_table,
            text="OBS Websocket Port:"
        ).grid(
            row=1,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.websocket_port_entry = ctk.CTkEntry(
            recording_table,
        )
        self.websocket_port_entry.grid(
            row=1,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )
        ctk.CTkLabel(
            recording_table,
            text="OBS Websocket Server:"
        ).grid(
            row=2,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.websocket_server_entry = ctk.CTkEntry(
            recording_table,
        )
        self.websocket_server_entry.grid(
            row=2,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )
        ctk.CTkLabel(
            recording_table,
            text="OBS Websocket Password"
        ).grid(
            row=3,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.recording_pass_entry = ctk.CTkEntry(
            recording_table,
            show="*"
        )

        self.recording_pass_entry.grid(
            row=3,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.test_OBS_button = ctk.CTkButton(
            recording_table,
            width=70,
            fg_color="#1d6866",
            hover_color="#174f4e",
            text="Test",
            command=self.test_obs
        )

        self.test_OBS_button.grid(
            row=3,
            column=2,
            padx=10,
            pady=5,
        )

        ctk.CTkLabel(
            recording_table,
            text="Auto Open OBS"
        ).grid(
            row=4,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.obs_dropdown = ctk.CTkOptionMenu(
            recording_table,
            values=["No","Yes"]
        )

        self.obs_dropdown.grid(
            row=4,
            column=1,
            padx=10,
            pady=5,
            sticky="w"
        )

        ctk.CTkLabel(
            recording_table,
            text="OBS link directory"
        ).grid(
            row=5,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.obs_path_entry = ctk.CTkEntry(
            recording_table
        )

        self.obs_path_entry.grid(
            row=5,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )
        ctk.CTkButton(
            recording_table,
            width=70,
            fg_color="#c84d44",
            hover_color="#9c3d37",
            text="Select",
            command=self.pick_obs_dir

        ).grid(
            row=5,
            column=2,
            padx=10,
            pady=5,
        )


        # =========================
        # API KEY
        # =========================

        api_frame = ctk.CTkFrame(self.scroll_frame)
        api_frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(
            api_frame,
            text="API Key",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=10)

        api_table = ctk.CTkFrame(
            api_frame,
            fg_color="transparent"
        )

        api_table.pack(
            fill="x",
            padx=15,
            pady=(0, 15)
        )

        api_table.grid_columnconfigure(1, weight=1)
        api_table.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(
            api_table,
            text="**IGNORE** API Key:"
        ).grid(
            row=0,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.api_key_entry = ctk.CTkEntry(
            api_table,
            show="*"
        )

        self.api_key_entry.grid(
            row=0,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.test_api_button = ctk.CTkButton(
            api_table,
            width=70,
            fg_color="#1d6866",
            hover_color="#174f4e",
            text="Test",
            command=self.test_api
        )

        self.test_api_button.grid(
            row=0,
            column=2,
            padx=10,
            pady=5,
        )

        ## OTHER SETTINGS
        ## EG AUTO OPEN OTHER APPS, such as ninjabrain or so

        other_frame = ctk.CTkFrame(self.scroll_frame)
        other_frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            other_frame,
            text="Other Settings",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=10)

        other_table = ctk.CTkFrame(
            other_frame,
            fg_color="transparent"
        )
        other_table.pack(
            fill="x",
            padx=15,
            pady=(0, 15)
        )

        other_table.grid_columnconfigure(1, weight=1)
        other_table.grid_columnconfigure(2, weight=0)


        ctk.CTkLabel(
            other_table,
            text="Auto Open Ninjabrain-Bot"
        ).grid(
            row=0,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.ninjabrain_dropdown = ctk.CTkOptionMenu(
            other_table,
            values=["No", "Yes"]
        )

        self.ninjabrain_dropdown.grid(
            row=0,
            column=1,
            padx=10,
            pady=5,
            sticky="w"
        )

        ctk.CTkLabel(
            other_table,
            text="Ninjabrain-Bot directory"
        ).grid(
            row=1,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.ninjabrain_path_entry = ctk.CTkEntry(
            other_table
        )

        self.ninjabrain_path_entry.grid(
            row=1,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )
        ctk.CTkButton(
            other_table,
            width=70,
            fg_color="#c84d44",
            hover_color="#9c3d37",
            text="Select",
            command=self.pick_ninja_dir

        ).grid(
            row=1,
            column=2,
            padx=10,
            pady=5,
        )

        ## EXPERIMENTAL SETTINGS
        ## Setting custom flags and such

        experimental_frame = ctk.CTkFrame(self.scroll_frame)
        experimental_frame.pack(
            fill="x",
            padx=20,
            pady=10
        )

        ctk.CTkLabel(
            experimental_frame,
            text="EXPERIMENTAL Settings (DONT EDIT BLINDLY)",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=10)

        experimental_table = ctk.CTkFrame(
            experimental_frame,
            fg_color="transparent"
        )
        experimental_table.pack(
            fill="x",
            padx=15,
            pady=(0, 15)
        )

        experimental_table.grid_columnconfigure(1, weight=1)
        experimental_table.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(
            experimental_table,
            text=r"Enable Logging"
        ).grid(
            row=0,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.logging_dropdown = ctk.CTkOptionMenu(
            experimental_table,
            values=["No", "Yes"]
        )

        self.logging_dropdown.grid(
            row=0,
            column=1,
            padx=10,
            pady=5,
            sticky="w"
        )


        ############################### START FLAG SETTING ###############################

        ctk.CTkLabel(
            experimental_table,
            text="Start Recording Flag"
        ).grid(
            row=1,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.start_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.start_flag_entry.grid(
            row=1,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.start_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.start_flag_entry.grid(
            row=1,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.start_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.start_flag_entry.grid(
            row=1,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        ############################### STOP FLAG SETTING ###############################

        ctk.CTkLabel(
            experimental_table,
            text="Stop Recording Flag"
        ).grid(
            row=2,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.stop_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.stop_flag_entry.grid(
            row=2,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.stop_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.stop_flag_entry.grid(
            row=2,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.stop_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.stop_flag_entry.grid(
            row=2,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        ############################### ChANGE SEED FLAG SETTING ###############################

        ctk.CTkLabel(
            experimental_table,
            text="Change Seed Recording Flag"
        ).grid(
            row=3,
            column=0,
            padx=10,
            pady=5,
            sticky="w"
        )

        self.change_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.change_flag_entry.grid(
            row=3,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.change_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.change_flag_entry.grid(
            row=3,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )

        self.change_flag_entry = ctk.CTkEntry(
            experimental_table
        )

        self.change_flag_entry.grid(
            row=3,
            column=1,
            padx=10,
            pady=5,
            sticky="ew"
        )


        # =========================
        # IMPORT / EXPORT BUTTONS
        # =========================

        import_export_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color="transparent"
        )

        import_export_frame.pack(
            fill="x",
            padx=20,
            pady=(5, 5)
        )

        ############################### IMPORT BUTTON ###############################
        ctk.CTkButton(
            import_export_frame,
            text="Import",
            width=60,
            height=30,
            command = self.import_settings
        ).pack(
            side="right",
            padx=(0, 45)
        )
        ############################### EXPORT BUTTON ###############################
        ctk.CTkButton(
            import_export_frame,
            text="Export",
            width=60,
            height=30,
            command = self.export_settings
        ).pack(
            side="right",
            padx=10
        )

        # =========================
        # CANCEL / SAVE BUTTONS
        # =========================

        action_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color="transparent"
        )

        action_frame.pack(
            fill="x",
            padx=20,
            pady=(5, 20)
        )

        ctk.CTkButton(
            action_frame,
            text="Cancel",
            width=180,
            height=50,
            command=lambda: app.show_page("menu")
        ).pack(
            side="left",
            expand=True,
            padx=(0, 10)
        )



        ctk.CTkButton(
            action_frame,
            text="Save",
            width=180,
            height=50,
            command=self.save_settings
        ).pack(
            side="right",
            expand=True,
            padx=(10, 0)
        )
        self.load_json_settings()

    def load_json_settings(self):
        write_to_logfile(logging_enabled, "load_json_settings() loading settings from json")
        config_dir = Path(user_config_dir(APP_NAME))
        config_dir.mkdir(parents=True, exist_ok=True)
        settings_file = config_dir / "settings.json"
        try:
            with settings_file.open("r", encoding="utf-8") as f:
                settings = json.load(f)
        except:
            #print("no settings")
            pass
        try:
            self.username_entry.delete(0, "end")
            self.username_entry.insert(0, settings["username"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing username")
            pass

        try:
            self.mc_path_entry.delete(0, "end")
            self.mc_path_entry.insert(0, settings["mc_path"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing mc path")
            pass

        try:
            self.mode_dropdown.set(settings["video_sort"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing video sort setting")
            pass

        try:
            self.video_path_entry.delete(0, "end")
            self.video_path_entry.insert(0, settings["video_path"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing video path setting")
            pass

        try:
            self.websocket_port_entry.delete(0, "end")
            self.websocket_port_entry.insert(0, settings["obs_port"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing obs port")
            pass

        try:
            self.websocket_server_entry.delete(0, "end")
            self.websocket_server_entry.insert(0, settings["obs_server"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing obs server")
            pass

        try:
            if keyring.get_password(APP_NAME, "OBSPASS") != "None":
                self.recording_pass_entry.delete(0, "end")
                self.recording_pass_entry.insert(0, keyring.get_password(APP_NAME, "OBSPASS"))
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing obs password")
            pass
        try:
            if keyring.get_password(APP_NAME, "API") != "None":
                self.api_key_entry.delete(0, "end")
                self.api_key_entry.insert(0, keyring.get_password(APP_NAME, "API"))
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing API key")
            pass

        try:
            self.obs_path_entry.delete(0, "end")
            self.obs_path_entry.insert(0, settings["obs_path"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing obs path")
            pass

        try:
            self.obs_dropdown.set(settings["obs_auto_open"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing obs auto open setting")
            pass

        try:
            self.ninjabrain_path_entry.delete(0, "end")
            self.ninjabrain_path_entry.insert(0, settings["ninja_path"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing ninjabrain bot path")
            pass

        try:
            self.ninjabrain_dropdown.set(settings["ninja_auto_open"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing ninjabrain bot auto open setting")
            pass

        try:
            self.logging_dropdown.set(settings["enable_logging"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing logging setting")
            pass

        try:
            self.start_flag_entry.delete(0, "end")
            self.start_flag_entry.insert(0, settings["start_flag"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing start_flag setting")
            self.start_flag_entry.insert(0, "[WorldCreator] creating new queue")
            pass

        try:
            self.stop_flag_entry.delete(0, "end")
            self.stop_flag_entry.insert(0, settings["stop_flag"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing stop flag setting")
            self.stop_flag_entry.insert(0, "[WorldCreator] Stopping 'mcsrranked")
            pass

        try:
            self.change_flag_entry.delete(0, "end")
            self.change_flag_entry.insert(0, settings["seed_change_flag"])
        except:
            write_to_logfile(logging_enabled, "load_json_settings() ERROR missing seed change flag")
            self.change_flag_entry.insert(0, "Everyone has agreed to the seed change vote")
            pass


    def save_settings(self):
        global logging_enabled

        #write_to_logfile(logging_enabled, "save_settings() saving settings")
        config_dir = Path(user_config_dir(APP_NAME))
        config_dir.mkdir(parents=True, exist_ok=True)
        settings_file = config_dir / "settings.json"

        #print("Saving settings...")

        settings = {
            "username": self.username_entry.get(),
            "uuid": get_uuid(self.username_entry.get()),
            "mc_path": self.mc_path_entry.get(),
            "video_sort": self.mode_dropdown.get(),

            "video_path": self.video_path_entry.get(),
            "obs_port": self.websocket_port_entry.get(),
            "obs_server": self.websocket_server_entry.get(),
            "obs_auto_open": self.obs_dropdown.get(),
            "obs_path": self.obs_path_entry.get(),
            "ninja_path": self.ninjabrain_path_entry.get(),
            "ninja_auto_open": self.ninjabrain_dropdown.get(),
            "enable_logging": self.logging_dropdown.get(),
            "start_flag": self.start_flag_entry.get(),
            "stop_flag": self.stop_flag_entry.get(),
            "seed_change_flag": self.change_flag_entry.get(),
        }

        with settings_file.open("w", encoding="utf-8") as f:
            json.dump(settings, f, indent=4)

        keyring.set_password(APP_NAME, "OBSPASS", self.recording_pass_entry.get())
        keyring.set_password(APP_NAME, "API", self.api_key_entry.get())


        if self.logging_dropdown.get() == "Yes":
            logging_enabled = True
        else:
            logging_enabled = False

        create_logfile(logging_enabled)
        write_to_logfile(logging_enabled, "save_settings() Saving settings")

        # Save your settings here
        self.app.show_page("menu")


    def export_settings(self):
        write_to_logfile(logging_enabled, "export_settings() started exporting settings")
        config_dir = Path(user_config_dir(APP_NAME))
        config_dir.mkdir(parents=True, exist_ok=True)
        settings_file = config_dir / "settings.json"

        with settings_file.open("r", encoding="utf-8") as f:
            settings = json.load(f)

        settings["obs_pass"] = keyring.get_password(APP_NAME, "OBSPASS")
        settings["api_pass"] = keyring.get_password(APP_NAME, "API")

        file_path = filedialog.asksaveasfilename(
            title="Save Settings",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if file_path:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(settings, f, indent=4)

        write_to_logfile(logging_enabled, "export_settings() finished exporting settings to: " + file_path)

    def import_settings(self):
        write_to_logfile(logging_enabled, "import_settings() started importing settings")
        file_path = filedialog.askopenfilename(
            title="Load Settings",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )

        if file_path:
            with open(file_path, "r", encoding="utf-8") as f:
                settings = json.load(f)

        keyring.set_password(APP_NAME, "OBSPASS", settings["obs_pass"])
        keyring.set_password(APP_NAME, "API", settings["api_pass"])

        config_dir = Path(user_config_dir(APP_NAME))
        config_dir.mkdir(parents=True, exist_ok=True)
        settings_file = config_dir / "settings.json"

        del settings["obs_pass"]
        del settings["api_pass"]

        with settings_file.open("w", encoding="utf-8") as f:
            json.dump(settings, f, indent=4)

        self.load_json_settings()

        write_to_logfile(logging_enabled, "import_settings() finished importing settings from: " + file_path)

    def pick_obs_dir(self):
        directory = os.path.join(
            os.getenv("PROGRAMDATA"),
            "Microsoft",
            "Windows",
            "Start Menu",
            "Programs"
        )

        path = filedialog.askopenfilename(
            parent=self.master,
            initialdir=directory,
            title="Pick OBS Shortcut",
            filetypes=[("Shortcut", "*.lnk"), ("All files", "*.*")]
        )

        if path:
            self.obs_path_entry.delete(0, "end")
            self.obs_path_entry.insert(0, path)


    def pick_dir(self):
        directory = find_mc_path()
        path = filedialog.askdirectory(parent=self.master,initialdir=directory)
        if path:
            self.mc_path_entry.delete(0, "end")
            self.mc_path_entry.insert(0, path)


    def pick_ninja_dir(self):
        directory = os.path.join(os.path.expanduser("~"), "Desktop")
        path = filedialog.askopenfilename(parent=self.master,initialdir=directory,title="Pick Ninjabrain-Bot Shortcut",filetypes=[("JAR files", "*.jar"), ("All files", "*.*")])
        if path:
            self.ninjabrain_path_entry.delete(0, "end")
            self.ninjabrain_path_entry.insert(0, path)


    def pick_recording_dir(self):
        directory = os.getenv("APPDATA")
        path = filedialog.askdirectory(parent=self.master,initialdir=directory)
        if path:
            self.video_path_entry.delete(0, "end")
            self.video_path_entry.insert(0, path)


    def test_api(self):
        response = requests.get("https://api.mcsrranked.com/users/katchper/matches")
        #print(response.status_code)
        if response.status_code == 200:
            self.test_api_button.configure(
                fg_color="#2bb041",
                hover_color="#1a6c28",
                text="Pass",
            )
        else:
            self.test_api_button.configure(
                fg_color="#863120",
                hover_color="#68281c",
                text="Fail",
            )

    def test_obs(self):
        self.test_OBS_button.configure(
            fg_color="#1d6866",
            hover_color="#174f4e",
            text="Test", )
        try:
            settings = load_settings()
            local_obs_host = settings["obs_server"]
            local_obs_port = settings["obs_port"]
            local_obs_password = settings["obs_pass"]

            local_obs_host = format_obs_host(local_obs_host)


            obs = ReqClient(
                host=local_obs_host,
                port=local_obs_port,
                password=local_obs_password,
            )
            obs.disconnect()

            self.test_OBS_button.configure(
                fg_color="#2bb041",
                hover_color="#1a6c28",
                text="Pass",)


        except:
            self.test_OBS_button.configure(
                fg_color="#863120",
                hover_color="#68281c",
                text="Fail",)




if __name__ == "__main__":
    app = App()
    app.mainloop()