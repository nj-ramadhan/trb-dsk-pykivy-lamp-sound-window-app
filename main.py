import os, sys, time
from kivy.config import Config
Config.set('kivy', 'keyboard_mode', 'system')

if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
    running_mode = 'Frozen/executable'
else:
    try:
        app_full_path = os.path.realpath(__file__)
        application_path = os.path.dirname(app_full_path)
        running_mode = "Non-interactive"
    except NameError:
        application_path = os.getcwd()
        running_mode = 'Interactive'

logger_name = f'app.log'
logger_dir = os.path.join(application_path, "logs")

from kivy.logger import Logger
from kivy.clock import Clock
from kivy.properties import StringProperty
import hashlib, threading
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.core.text import LabelBase
from kivy.uix.screenmanager import ScreenManager
from kivymd.font_definitions import theme_font_styles
from kivymd.uix.screen import MDScreen
from kivymd.uix.label import MDLabel
from kivymd.uix.card import MDCard
from kivymd.uix.textfield import MDTextField
from kivy.metrics import dp
from kivymd.toast import toast
from kivymd.app import MDApp
import numpy as np
import configparser, hashlib, mysql.connector, bcrypt
from pymodbus.client import ModbusTcpClient
from fpdf import FPDF
from kivy.resources import resource_add_path
from kivymd.uix.datatables import MDDataTable
import pyaudio, audioop
from math import log10
from collections import deque
import serial.tools.list_ports as ports, serial
from attr import s
import serial
from serial.tools import list_ports


import ssl
import datetime


colors = {
    "Red"   : {"A200": "#FF2A2A","A500": "#FF8080","A700": "#FFD5D5",},
    "Gray"  : {"200": "#CCCCCC","500": "#ECECEC","700": "#F9F9F9",},
    "Blue"  : {"200": "#4471C4","500": "#5885D8","700": "#6C99EC",},
    "Green" : {"200": "#2CA02C","500": "#2DB97F", "700": "#D5FFD5",},
    "Yellow": {"200": "#ffD42A","500": "#ffE680","700": "#fff6D5",},

    "Light" : {"StatusBar": "E0E0E0","AppBar": "#202020","Background": "#EEEEEE","CardsDialogs": "#FFFFFF","FlatButtonDown": "#CCCCCC",},
    "Dark"  : {"StatusBar": "101010","AppBar": "#E0E0E0","Background": "#111111","CardsDialogs": "#222222","FlatButtonDown": "#DDDDDD",},
}

# --- MODEL KALIBRASI SOUND LEVEL METER ---
# Nilai default (dipakai kalau [calibration_slm] di config.ini kosong/tidak valid).
# Titik kalibrasi aktif disimpan di config.ini dan bisa diubah lewat screen Kalibrasi SLM.
DEFAULT_CAL_RMS = [0.2400, 0.3055, 0.3789, 0.4888, 0.6276, 0.7417, 0.9718]
DEFAULT_CAL_DB = [52.0, 60.3, 65.5, 74.6, 84.7, 94.3, 105.0]

def buat_model_kalibrasi(rms_values, db_values):
    """Fit polinomial dB = f(RMS). Orde 2 bila >= 3 titik, orde 1 bila hanya 2 titik."""
    rms_values = np.asarray(rms_values, dtype=float)
    db_values = np.asarray(db_values, dtype=float)
    orde = 2 if len(rms_values) >= 3 else 1
    return np.poly1d(np.polyfit(rms_values, db_values, orde))

cal_rms_values = list(DEFAULT_CAL_RMS)
cal_db_values = list(DEFAULT_CAL_DB)
db_conversion_model = buat_model_kalibrasi(cal_rms_values, cal_db_values)

def terapkan_kalibrasi(rms_values, db_values):
    """Ganti model kalibrasi yang sedang dipakai aplikasi."""
    global cal_rms_values, cal_db_values, db_conversion_model
    db_conversion_model = buat_model_kalibrasi(rms_values, db_values)
    cal_rms_values = [float(x) for x in rms_values]
    cal_db_values = [float(x) for x in db_values]

def konversi_ke_db(amplitudo_rms):
    if amplitudo_rms < 0.001:
        return 0.0  
    db_value = db_conversion_model(amplitudo_rms)
    return db_value
#-------------------------------------------------------

config_name = 'config.ini'
if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
    running_mode = 'Frozen/executable'
else:
    try:
        app_full_path = os.path.realpath(__file__)
        application_path = os.path.dirname(app_full_path)
        running_mode = "Non-interactive (e.g. 'python myapp.py')"
    except NameError:
        application_path = os.getcwd()
        running_mode = 'Interactive'

config_full_path = os.path.join(application_path, config_name)
config = configparser.ConfigParser()
config.read(config_full_path)

## App Setting
APP_TITLE = config['app']['APP_TITLE']
APP_SUBTITLE = config['app']['APP_SUBTITLE']
IMG_LOGO_PEMKAB = config['app']['IMG_LOGO_PEMKAB']
IMG_LOGO_DISHUB = config['app']['IMG_LOGO_DISHUB']
LB_PEMKAB = config['app']['LB_PEMKAB']
LB_DISHUB = config['app']['LB_DISHUB']
LB_UNIT = config['app']['LB_UNIT']
LB_UNIT_ADDRESS = config['app']['LB_UNIT_ADDRESS']

# SQL setting
DB_HOST = "187.77.112.162"
DB_USER = "IntegrasiPnd@"
DB_PASSWORD = "@PndIntegrated26"
DB_NAME = "pkbpandeglang"
mydb = None
TB_DATA = "tb_cekident"
TB_USER = "users"
TB_MERK = "merk"
TB_BAHAN_BAKAR = "bahanbakar"
TB_WARNA = "warna"
TB_DATA_MASTER = "identkendaraan"

FTP_HOST = "76.13.16.159"
FTP_USER = "root"
FTP_PASS = "@PLandak2026"

# system setting
TIME_OUT = int(config['setting']['TIME_OUT'])
COUNT_STARTING = int(config['setting']['COUNT_STARTING'])
COUNT_ACQUISITION = int(config['setting']['COUNT_ACQUISITION'])
UPDATE_CAROUSEL_INTERVAL = float(config['setting']['UPDATE_CAROUSEL_INTERVAL'])
UPDATE_CONNECTION_INTERVAL = float(config['setting']['UPDATE_CONNECTION_INTERVAL'])
GET_DATA_INTERVAL = float(config['setting']['GET_DATA_INTERVAL'])

COM_PORT_WTM = config['setting']['COM_PORT_WTM']
# Nama (atau sebagian nama) mikrofon untuk SLM. Kosong = pakai mic default Windows.
MIC_DEVICE = config.get('setting', 'MIC_DEVICE', fallback='').strip()

def baca_kalibrasi_slm_dari_config():
    """Baca titik kalibrasi SLM dari [calibration_slm] di config.ini."""
    try:
        rms = [float(x) for x in config.get('calibration_slm', 'rms_values').split(',') if x.strip()]
        db = [float(x) for x in config.get('calibration_slm', 'db_values').split(',') if x.strip()]
        if len(rms) >= 2 and len(rms) == len(db):
            return rms, db
        print("Kalibrasi SLM di config.ini tidak valid, memakai nilai default.")
    except Exception as e:
        print(f"Kalibrasi SLM di config.ini tidak ditemukan ({e}), memakai nilai default.")
    return None, None

def simpan_kalibrasi_slm_ke_config(rms_values, db_values):
    """Tulis titik kalibrasi ke config.ini. Hanya baris rms_values/db_values di
    [calibration_slm] yang diganti, supaya komentar dan isi lain tidak berubah."""
    rms_text = ', '.join(f'{x:.4f}' for x in rms_values)
    db_text = ', '.join(f'{x:.1f}' for x in db_values)
    with open(config_full_path, 'r', encoding='utf-8', newline='') as f:
        isi = f.read()
    nl = '\r\n' if '\r\n' in isi else '\n'
    baris = isi.split(nl)
    hasil, di_section, ditulis = [], False, set()
    for b in baris:
        teks = b.strip()
        if teks.startswith('[') and teks.endswith(']'):
            if di_section:
                if 'rms_values' not in ditulis: hasil.append(f'rms_values = {rms_text}')
                if 'db_values' not in ditulis: hasil.append(f'db_values = {db_text}')
                ditulis.update(['rms_values', 'db_values'])
            di_section = (teks.lower() == '[calibration_slm]')
        elif di_section and teks.split('=')[0].strip().lower() == 'rms_values':
            hasil.append(f'rms_values = {rms_text}'); ditulis.add('rms_values'); continue
        elif di_section and teks.split('=')[0].strip().lower() == 'db_values':
            hasil.append(f'db_values = {db_text}'); ditulis.add('db_values'); continue
        hasil.append(b)
    if not di_section and not ditulis:
        hasil += ['', '[calibration_slm]']
        di_section = True
    if di_section:
        while hasil and hasil[-1] == '':
            hasil.pop()
        if 'rms_values' not in ditulis: hasil.append(f'rms_values = {rms_text}')
        if 'db_values' not in ditulis: hasil.append(f'db_values = {db_text}')
    with open(config_full_path, 'w', encoding='utf-8', newline='') as f:
        f.write(nl.join(hasil) + nl)
    config.read(config_full_path)

_rms_cfg, _db_cfg = baca_kalibrasi_slm_dari_config()
if _rms_cfg:
    terapkan_kalibrasi(_rms_cfg, _db_cfg)
print(f"Kalibrasi SLM aktif: {len(cal_rms_values)} titik")

# system standard
STANDARD_MIN_SLM = float(config['standard']['STANDARD_MIN_SLM']) # in dbm
STANDARD_MAX_SLM = float(config['standard']['STANDARD_MAX_SLM']) # in dbm
STANDARD_MIN_WTM = float(config['standard']['STANDARD_MIN_WTM']) # in %

FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100
CHUNK = 1024
RECORD_SECONDS = 0.8
WIDTH = 2
dt_id_user = 1
dt_foto_user = ""
db_slm_value = np.array([0.0])
dt_slm_value = 0
dt_slm_flag = 0
dt_slm_user = 1
dt_slm_post = str(time.strftime("%Y/%m/%d %H:%M:%S", time.localtime()))
dt_wtm_value = 0
dt_wtm_flag = 0
dt_wtm_user = 1
dt_wtm_post = str(time.strftime("%Y/%m/%d %H:%M:%S", time.localtime()))
dt_user = ""
dt_no_antrian = ""
dt_no_pol = ""
dt_no_uji = ""
dt_nama = ""
dt_jenis_kendaraan = ""

dt_dash_pendaftaran = 0
dt_dash_belum_uji = 0
dt_dash_sudah_uji = 0
wtm_device = None 
wtm_arr_val_ref = None
wtm_arr_data_ref = None

def cari_mic_device(pa, nama):
    """Cari index mic input yang namanya mengandung `nama` (tidak peka huruf besar/kecil).
    Mengutamakan host API MME (sama seperti default PyAudio). Return None jika tidak ketemu."""
    if not nama:
        return None
    kandidat = []
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        if info.get('maxInputChannels', 0) > 0 and nama.lower() in info['name'].lower():
            host = pa.get_host_api_info_by_index(info['hostApi'])['name']
            kandidat.append((0 if host == 'MME' else 1, i, info['name']))
    if not kandidat:
        return None
    kandidat.sort()
    return kandidat[0][1]

audio = None
mic_index = None
stream = None
flag_slm_stat = False  # True = mic SLM tersedia (online)
slm_ada_hasil = False  # True = pengukuran SLM sudah selesai dan ada hasil yang bisa disimpan

def mic_slm_tersedia():
    """Mic SLM dianggap online kalau mic di config (mic_device) ditemukan,
    atau, bila mic_device kosong, Windows punya mic default."""
    if audio is None:
        return False
    if MIC_DEVICE:
        return mic_index is not None
    try:
        audio.get_default_input_device_info()
        return True
    except Exception:
        return False

def cek_status_mic_slm():
    """Muat ulang daftar perangkat audio (supaya mic yang dicabut/dicolok terdeteksi)
    dan perbarui flag_slm_stat. Tidak dilakukan saat stream mic sedang dipakai."""
    global audio, mic_index, flag_slm_stat
    if stream is not None:
        flag_slm_stat = True
        return flag_slm_stat
    status_lama = flag_slm_stat
    try:
        if audio is not None:
            audio.terminate()
        audio = pyaudio.PyAudio()
        mic_index = cari_mic_device(audio, MIC_DEVICE)
        flag_slm_stat = mic_slm_tersedia()
    except Exception as e:
        print(f"Error cek mic SLM: {e}")
        flag_slm_stat = False
    if flag_slm_stat != status_lama:
        print(f"Status mic SLM: {'Online' if flag_slm_stat else 'Offline'}")
    return flag_slm_stat

try:
    audio = pyaudio.PyAudio()
    mic_index = cari_mic_device(audio, MIC_DEVICE)
    if MIC_DEVICE and mic_index is None:
        print(f"Mic '{MIC_DEVICE}' tidak ditemukan, memakai mic default Windows.")
    mic_name = audio.get_device_info_by_index(mic_index)['name'] if mic_index is not None else audio.get_default_input_device_info()['name']
    print(f"SLM memakai mic: {mic_name}")
    flag_slm_stat = mic_slm_tersedia()
except Exception as e:
    toast_msg = f'Error inisialisasi audio: {e}'
    print(toast_msg)

def tutup_stream_mic():
    """Tutup stream mic kalau sedang terbuka."""
    global stream
    if stream is not None:
        try:
            if stream.is_active():
                stream.stop_stream()
        except Exception:
            pass
        try:
            stream.close()
        except Exception:
            pass
    stream = None

mic_rms_maks = 0.0  # RMS tertinggi sejak terakhir dibaca, diisi oleh callback
mic_rms_terakhir = deque(maxlen=int(RATE / CHUNK))  # RMS per blok selama ~1 detik terakhir (untuk kalibrasi)

def _callback_mic(in_data, frame_count, time_info, status):
    """Dipanggil PyAudio untuk setiap blok audio, jadi tidak ada suara yang terlewat."""
    global mic_rms_maks
    normalized_data = np.frombuffer(in_data, dtype=np.int16) / 32768.0
    rms = float(np.sqrt(np.mean(normalized_data**2)))
    mic_rms_terakhir.append(rms)
    if rms > mic_rms_maks:
        mic_rms_maks = rms
    return (None, pyaudio.paContinue)

def buka_stream_mic():
    """Buka stream mic baru. Stream sengaja dibuka per pengujian (bukan sekali saat
    aplikasi start), karena stream yang dibiarkan terbuka lama bisa error -9999 di Windows."""
    global stream, mic_rms_maks
    tutup_stream_mic()
    mic_rms_maks = 0.0
    mic_rms_terakhir.clear()
    stream = audio.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True,
                        input_device_index=mic_index, frames_per_buffer=CHUNK,
                        stream_callback=_callback_mic)
    stream.start_stream()
    return stream

def baca_rms_maks_mic():
    """Kembalikan RMS tertinggi sejak pembacaan terakhir, lalu reset."""
    global mic_rms_maks
    if stream is None or not stream.is_active():
        raise IOError("Stream mic tidak aktif")
    rms_maks = mic_rms_maks
    mic_rms_maks = 0.0
    return rms_maks

class ScreenHome(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenHome, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)

    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
        Clock.schedule_interval(self.regular_update_carousel, UPDATE_CAROUSEL_INTERVAL)

    def regular_update_carousel(self, dt):
        try:
            self.ids.carousel.index += 1
            
        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tampilan Carousel'
            toast_msg = f'Error Update Carousel: {e}'
            toast(toast_msg)               

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Error Navigate to Home Screen: {e}'
            toast(toast_msg)        

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast(f"Anda sudah login sebagai {dt_user}")

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Login'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")       

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

def isi_header_footer(screen):
    """Isi judul, subjudul, logo, dan identitas unit dari config.ini ke sebuah screen."""
    isian = {
        'lb_title': APP_TITLE, 'lb_subtitle': APP_SUBTITLE,
        'lb_pemkab': LB_PEMKAB, 'lb_dishub': LB_DISHUB,
        'lb_unit': LB_UNIT, 'lb_unit_address': LB_UNIT_ADDRESS,
    }
    for id_widget, teks in isian.items():
        if id_widget in screen.ids:
            screen.ids[id_widget].text = teks
    if 'img_pemkab' in screen.ids:
        screen.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
    if 'img_dishub' in screen.ids:
        screen.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'

class ScreenLogin(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenLogin, self).__init__(**kwargs)
        Clock.schedule_once(lambda dt: isi_header_footer(self), 1)

    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE  
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def exec_cancel(self):
        try:
            self.ids.tx_username.text = ""
            self.ids.tx_password.text = ""    

        except Exception as e:
            toast_msg = f'error Login: {e}'

    def exec_login(self):
        global mydb, dt_id_user, dt_user, dt_foto_user, dt_slm_user, dt_wtm_user
        screen_main = self.screen_manager.get_screen('screen_main')

        mycursor = None
        try:
            input_email = self.ids.tx_username.text.strip()  # tx_username digunakan untuk input email
            input_password = self.ids.tx_password.text

            if not input_email or not input_password:
                toast("Email dan password wajib diisi")
                return

            # exec_reload_database sudah menampilkan toast sendiri kalau gagal
            if not screen_main.exec_reload_database():
                return

            mycursor = mydb.cursor()
            # Hanya user sound level / window tint (tipe_user = '8') yang boleh login
            query = "SELECT id, name, email, password, id_sumber FROM web_users WHERE email = %s AND tipe_user = '8'"

            mycursor.execute(query, (input_email,))
            myresult = mycursor.fetchone()

            if myresult:
                db_name = myresult[1]
                db_hashed_password = myresult[3]
                db_id_sumber = myresult[4]
                if isinstance(db_hashed_password, (bytes, bytearray)):
                    db_hashed_password = bytes(db_hashed_password).decode('utf-8')

                # Verifikasi menggunakan Bcrypt (password NULL/kosong di DB dianggap tidak cocok)
                if db_hashed_password and bcrypt.checkpw(input_password.encode('utf-8'), db_hashed_password.encode('utf-8')):
                    toast(f"Berhasil Masuk, Selamat Datang {db_name}")
                    Logger.info(f"{self.name}: Berhasil Masuk, {db_name}")

                    # Simpan data ke variabel global
                    dt_id_user = db_id_sumber
                    dt_user = db_name
                    dt_foto_user = "" # web_users biasanya tidak ada kolom image
                    dt_slm_user = dt_id_user
                    dt_wtm_user = dt_id_user

                    self.ids.tx_username.text = ""
                    self.ids.tx_password.text = ""
                    self.screen_manager.current = 'screen_main'
                else:
                    toast("maaf username dan password tidak sesuai")
            else:
                toast("maaf username dan password tidak sesuai")

        except Exception as e:
            Logger.error(f"Login Error: {e}")
            toast("Gagal masuk, periksa koneksi database")

        finally:
            if mycursor is not None:
                try:
                    mycursor.close()
                except Exception:
                    pass

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Awal'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")      

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast_msg = f"Anda sudah login sebagai {dt_user}"
                toast(toast_msg)
                Logger.info(f"{self.name}: {toast_msg}")  

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Login'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")    

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

class ScreenMain(MDScreen):   
    def __init__(self, **kwargs):
        super(ScreenMain, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)                 

    def delayed_init(self, dt):
        global flag_conn_stat, flag_play
        global count_starting, count_get_data

        flag_conn_stat = False
        flag_play = False

        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE              
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

        count_starting = COUNT_STARTING
        count_get_data = COUNT_ACQUISITION
        
        Clock.schedule_interval(self.regular_update_display, 1)
        Clock.schedule_interval(self.regular_update_connection, UPDATE_CONNECTION_INTERVAL)
        self.load_wtm_reference_data()
        self.exec_reload_database()
        self.exec_reload_table()

    def on_antrian_row_press(self, instance):
            global dt_no_antrian, dt_no_pol, dt_no_uji, dt_nama, dt_slm_flag, dt_wtm_flag
            global dt_merk, dt_type, dt_jenis_kendaraan, dt_jbb, dt_bahan_bakar, dt_warna
            global db_antrian, db_merk

            try:
                row = int(str(instance.id).replace("card_antrian",""))
                dt_no_antrian          = f"{db_antrian[0, row]}"
                dt_no_pol              = f"{db_antrian[1, row]}"
                dt_no_uji              = f"{db_antrian[2, row]}"
                # PENTING: Ubah flag menjadi teks yang lebih deskriptif untuk ditampilkan di menu
                dt_slm_flag            = 'Lulus' if (int(db_antrian[3, row]) == 1) else 'Tidak Lulus' if (int(db_antrian[3, row]) == 0) else 'Belum Uji'
                dt_wtm_flag            = 'Lulus' if (int(db_antrian[4, row]) == 1) else 'Tidak Lulus' if (int(db_antrian[4, row]) == 0) else 'Belum Uji'
                dt_nama                = f"{db_antrian[5, row]}"
                dt_merk                = f"{db_merk[np.where(db_merk == db_antrian[6, row])[0][0],1]}"
                dt_type                = f"{db_antrian[7, row]}"
                dt_jenis_kendaraan     = f"{db_antrian[8, row]}"
                dt_jbb                 = f"{db_antrian[9, row]}"
                dt_bahan_bakar         = f"{db_antrian[10, row]}"
                dt_warna               = f"{db_antrian[11, row]}"
                
                # Ganti pemanggilan exec_start() dengan navigasi ke menu
                self.manager.current = 'screen_menu' # <-- INI PERUBAHANNYA

            except Exception as e:
                toast_msg = f'Error Execute Command from Table Row: {e}'
                toast(toast_msg)

    def regular_update_display(self, dt):
        global flag_conn_stat
        global count_starting, count_get_data
        global dt_user, dt_no_antrian, dt_no_pol, dt_no_uji, dt_nama, dt_jenis_kendaraan
        global dt_slm_flag, dt_slm_value, dt_slm_user, dt_slm_post
        global dt_wtm_flag, dt_wtm_value, dt_wtm_user, dt_wtm_post
        
        try:
            screen_home = self.screen_manager.get_screen('screen_home')
            screen_login = self.screen_manager.get_screen('screen_login')
            screen_menu = self.screen_manager.get_screen('screen_menu')
            screen_slm = self.screen_manager.get_screen('screen_slm')
            screen_wtm = self.screen_manager.get_screen('screen_wtm')
            screen_calibration_slm = self.screen_manager.get_screen('screen_calibration_slm')

            self.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            self.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_home.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_home.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_login.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_login.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_menu.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_menu.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_slm.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_slm.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_wtm.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_wtm.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_calibration_slm.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_calibration_slm.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))

            self.ids.lb_dash_pendaftaran.text = str(dt_dash_pendaftaran)
            self.ids.lb_dash_belum_uji.text = str(dt_dash_belum_uji)
            self.ids.lb_dash_sudah_uji.text = str(dt_dash_sudah_uji)

            screen_slm.ids.lb_no_antrian.text = str(dt_no_antrian)
            screen_slm.ids.lb_no_reg.text = str(dt_no_pol)
            screen_slm.ids.lb_no_uji.text = str(dt_no_uji)
            screen_slm.ids.lb_nama.text = str(dt_nama)
            screen_slm.ids.lb_jenis_kendaraan.text = str(dt_jenis_kendaraan)

            screen_wtm.ids.lb_no_antrian.text = str(dt_no_antrian)
            screen_wtm.ids.lb_no_reg.text = str(dt_no_pol)
            screen_wtm.ids.lb_no_uji.text = str(dt_no_uji)
            screen_wtm.ids.lb_nama.text = str(dt_nama)
            screen_wtm.ids.lb_jenis_kendaraan.text = str(dt_jenis_kendaraan)

            # SLM manual: MULAI aktif saat tidak mengukur, SIMPAN hanya kalau sudah ada hasil
            screen_slm.ids.bt_start.disabled = flag_play
            screen_slm.ids.bt_start.text = "ULANGI" if slm_ada_hasil else "MULAI"
            screen_slm.ids.bt_start.icon = "reload" if slm_ada_hasil else "play"
            screen_slm.ids.bt_save.disabled = flag_play or not slm_ada_hasil

            if(not flag_play):
                screen_wtm.ids.bt_save.md_bg_color = colors['Green']['200']
                screen_wtm.ids.bt_save.disabled = False
                screen_wtm.ids.bt_reload.md_bg_color = colors['Red']['A200']
                screen_wtm.ids.bt_reload.disabled = False
            else:
                screen_wtm.ids.bt_reload.disabled = True
                screen_wtm.ids.bt_save.disabled = True

            # Status koneksi alat: WTM (serial) dan SLM (mic), hijau = online, merah = offline
            hijau, merah = "2CA02C", "FF2A2A"
            teks_wtm = f"[color={hijau}]WTM Online[/color]" if flag_conn_stat else f"[color={merah}]WTM Offline[/color]"
            teks_slm = f"[color={hijau}]SLM Online[/color]" if flag_slm_stat else f"[color={merah}]SLM Offline[/color]"
            teks_status = f"{teks_wtm}\n{teks_slm}"  # bersusun: WTM di atas, SLM di bawah
            for layar in (self, screen_home, screen_login, screen_menu, screen_slm, screen_wtm, screen_calibration_slm):
                layar.ids.lb_comm.markup = True
                layar.ids.lb_comm.color = (1, 1, 1, 1)
                layar.ids.lb_comm.text = teks_status

            if(count_starting <= 0):
                screen_slm.ids.lb_test_subtitle.text = "MENGUKUR..." if flag_play else "HASIL PENGUKURAN"
                screen_slm.ids.lb_sound.text = str(np.round(dt_slm_value, 2))
                screen_wtm.ids.lb_test_subtitle.text = "HASIL PENGUKURAN"
                screen_wtm.ids.lb_window_tint.text = str(np.round(dt_wtm_value, 2))

                if(dt_slm_value >= STANDARD_MIN_SLM and dt_slm_value <= STANDARD_MAX_SLM):
                    screen_slm.ids.lb_info.text = f"Ambang Batas Kebisingan adalah {STANDARD_MIN_SLM} dB hingga {STANDARD_MAX_SLM} dB.\nKendaraan Anda Memiliki Tingkat Kebisingan Suara Klakson Dalam Range Ambang Batas"
                elif(dt_slm_value < STANDARD_MIN_SLM):
                    screen_slm.ids.lb_info.text = f"Ambang Batas Kebisingan adalah {STANDARD_MIN_SLM} dB hingga {STANDARD_MAX_SLM} dB.\nKendaraan Anda Memiliki Tingkat Kebisingan Suara Klakson Dibawah Ambang Batas"
                elif(dt_slm_value > STANDARD_MAX_SLM):
                    screen_slm.ids.lb_info.text = f"Ambang Batas Kebisingan adalah {STANDARD_MIN_SLM} dB hingga {STANDARD_MAX_SLM} dB.\nKendaraan Anda Memiliki Tingkat Kebisingan Suara Klakson Diatas Ambang Batas"
                if(dt_wtm_value >= STANDARD_MIN_WTM):
                    screen_wtm.ids.lb_info.text = f"Ambang Batas Tingkat Meneruskan Cahaya pada Kaca Kendaraan adalah {STANDARD_MIN_WTM} %.\nKaca Kendaraan Anda Memiliki Tingkat Meneruskan Cahaya Dalam Range Ambang Batas"
                else:
                    screen_wtm.ids.lb_info.text = f"Ambang Batas Tingkat Meneruskan Cahaya pada Kaca Kendaraan adalah {STANDARD_MIN_WTM} %.\nKaca Kendaraan Anda Memiliki Tingkat Meneruskan Cahaya Diluar Ambang Batas"
                                                                
            elif(count_starting > 0):
                if(flag_play):
                    screen_slm.ids.lb_test_subtitle.text = "MEMULAI PENGUKURAN"
                    screen_slm.ids.lb_sound.text = str(count_starting)
                    screen_slm.ids.lb_info.text = "Silahkan Nyalakan Klakson Kendaraan"                    
                    screen_wtm.ids.lb_test_subtitle.text = "MEMULAI PENGUKURAN"
                    screen_wtm.ids.lb_window_tint.text = str(count_starting)
                    screen_wtm.ids.lb_info.text = "Silahkan Tekan Tombol Pengukuran Alat WTM"

            if(count_get_data <= 0):
                if(not flag_play):
                    if(dt_slm_value >= STANDARD_MIN_SLM and dt_slm_value <= STANDARD_MAX_SLM):
                        screen_slm.ids.lb_test_result.md_bg_color = colors['Green']['200']
                        screen_slm.ids.lb_test_result.text = "LULUS"
                        dt_slm_flag = "Lulus"
                        screen_slm.ids.lb_test_result.text_color = colors['Green']['700']
                    else:
                        screen_slm.ids.lb_test_result.md_bg_color = colors['Red']['A200']
                        screen_slm.ids.lb_test_result.text = "TIDAK LULUS"
                        dt_slm_flag = "Tidak Lulus"
                        screen_slm.ids.lb_test_result.text_color = colors['Red']['A700']   

                    if(dt_wtm_value <= STANDARD_MIN_WTM):
                        screen_wtm.ids.lb_test_result.md_bg_color = colors['Green']['200']
                        screen_wtm.ids.lb_test_result.text = "LULUS"
                        dt_wtm_flag = "Lulus"
                        screen_wtm.ids.lb_test_result.text_color = colors['Green']['700']
                    else:
                        screen_wtm.ids.lb_test_result.md_bg_color = colors['Red']['A200']
                        screen_wtm.ids.lb_test_result.text = "TIDAK LULUS"
                        dt_wtm_flag = "Tidak Lulus"
                        screen_wtm.ids.lb_test_result.text_color = colors['Red']['A700']

            elif(count_get_data > 0):
                    screen_slm.ids.lb_test_result.md_bg_color = colors['Gray']['500']
                    screen_slm.ids.lb_test_result.text = ""                    
                    screen_wtm.ids.lb_test_result.md_bg_color = "#EEEEEE"
                    screen_wtm.ids.lb_test_result.text = ""
            
            self.ids.bt_logout.disabled = False if dt_user != '' else True

            self.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_home.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_login.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_menu.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_slm.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_wtm.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_calibration_slm.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'

        except Exception as e:
            toast_msg = f'Error Update Display: {e}'
            toast(toast_msg)       

    def regular_update_connection(self, dt):
        global flag_conn_stat, wtm_device

        # Cek mic SLM (mic yang dicabut/dicolok ikut terdeteksi)
        if not flag_play:
            cek_status_mic_slm()

        try:
            if wtm_device and wtm_device.is_open:
                flag_conn_stat = True
                return 
            found_port = False
            com_ports = list(ports.comports())
            for port in com_ports:
                if port.name == COM_PORT_WTM:
                    found_port = True
                    break 

            if found_port:
                if not (wtm_device and wtm_device.is_open):
                    print(f"Menemukan port {COM_PORT_WTM}. Mencoba menghubungkan...")
                    wtm_device = serial.Serial(
                        port=COM_PORT_WTM,
                        baudrate=115200, 
                        parity=serial.PARITY_NONE,
                        stopbits=serial.STOPBITS_ONE, 
                        bytesize=serial.EIGHTBITS, 
                        timeout=1 
                    )
                    flag_conn_stat = True
                    toast(f"WTM Terhubung di {COM_PORT_WTM}")
            else:
                if wtm_device and wtm_device.is_open:
                    wtm_device.close()
                wtm_device = None
                flag_conn_stat = False

        except serial.SerialException as e:
            toast(f"Error Serial: {e}")
            if wtm_device:
                wtm_device.close()
            wtm_device = None
            flag_conn_stat = False
        except Exception as e:
            toast(f'Error koneksi WTM: {e}')
            flag_conn_stat = False

    def exec_reload_database(self):
        global mydb
        # Tutup koneksi lama dulu supaya koneksi tidak menumpuk di server MySQL
        old_db = globals().get('mydb')
        if old_db is not None:
            try:
                old_db.close()
            except Exception:
                pass
        mydb = None

        try:
            mydb = mysql.connector.connect(host = DB_HOST,user = DB_USER,password = DB_PASSWORD,database = DB_NAME)
            return True
        except Exception as e:
            toast_msg = f'Gagal Menginisiasi Database'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")
            return False

    def exec_reload_table(self):
        global mydb, db_antrian, db_merk
        global dt_dash_pendaftaran, dt_dash_belum_uji, dt_dash_sudah_uji

        try:
            tb_antrian = mydb.cursor(buffered=True)
            query = f"""
            SELECT
                noantrian, nopol, nouji, slm_flag, wtm_flag,
                user, merk, type, idjeniskendaraan, jbb, bahan_bakar, warna
            FROM {TB_DATA}
            WHERE slm_flag = 2 OR wtm_flag = 2"""
            tb_antrian.execute(query)
            result_tb_antrian = tb_antrian.fetchall()
            print("==============================================")
            print(f"Hasil mentah dari fetchall(): {result_tb_antrian}")
            print(f"Jumlah baris yang diterima: {len(result_tb_antrian)}")
            print("==============================================")
            mydb.commit()
            db_antrian = np.array(result_tb_antrian).T
            db_pendaftaran = np.array(result_tb_antrian)
            dt_dash_pendaftaran = db_pendaftaran[:,3].size
            dt_dash_belum_uji = np.where(db_pendaftaran[:,3] == 0)[0].size
            dt_dash_sudah_uji = np.where(db_pendaftaran[:,3] == 1)[0].size

            tb_merk = mydb.cursor(buffered=True)
            tb_merk.execute(f"SELECT ID, DESCRIPTION FROM {TB_MERK}")
            result_tb_merk = tb_merk.fetchall()
            mydb.commit()
            db_merk = np.array(result_tb_merk)
        except Exception as e:
            toast_msg = f'Error Fetch Database: {e}'
            print(toast_msg)

        try:
            layout_list = self.ids.layout_list
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Error Remove Widget: {e}'
            print(toast_msg)
        
        try:           
            layout_list = self.ids.layout_list
            for i in range(db_antrian[0,:].size):
                layout_list.add_widget(
                    MDCard(
                        MDLabel(text=f"{db_antrian[0, i]}", size_hint_x= 0.05),
                        MDLabel(text=f"{db_antrian[1, i]}", size_hint_x= 0.08),
                        MDLabel(text=f"{db_antrian[2, i]}", size_hint_x= 0.08),
                        MDLabel(text='Lulus' if (int(db_antrian[3, i]) == 1) else 'Tidak Lulus' if (int(db_antrian[3, i]) == 0) else 'Belum Uji', size_hint_x= 0.07),
                        MDLabel(text='Lulus' if (int(db_antrian[4, i]) == 1) else 'Tidak Lulus' if (int(db_antrian[4, i]) == 0) else 'Belum Uji', size_hint_x= 0.07),
                        MDLabel(text=f"{db_antrian[5, i]}", size_hint_x= 0.19),
                        MDLabel(text=f"{db_merk[np.where(db_merk == db_antrian[6, i])[0][0],1]}", size_hint_x= 0.08),
                        MDLabel(text=f"{db_antrian[7, i]}", size_hint_x= 0.08),
                        MDLabel(text=f"{db_antrian[8, i]}", size_hint_x= 0.15),
                        MDLabel(text=f"{db_antrian[9, i]}", size_hint_x= 0.05),
                        MDLabel(text=f"{db_antrian[10, i]}", size_hint_x= 0.08),
                        MDLabel(text=f"{db_antrian[11, i]}", size_hint_x= 0.08),

                        ripple_behavior = True,
                        on_press = self.on_antrian_row_press,
                        padding = 20,
                        id=f"card_antrian{i}",
                        size_hint_y=None,
                        height="60dp",
                        )
                    )

        except Exception as e:
            toast_msg = f'Error Reload Table: {e}'
            print(toast_msg)

    def reset_data(self):
        global db_slm_value, count_starting, count_get_data, dt_slm_value        
        count_starting = COUNT_STARTING
        count_get_data = COUNT_ACQUISITION
        dt_slm_value = 0.0
        db_slm_value = np.array([0.0])

    def regular_get_data_slm(self, dt):
        global flag_play, slm_ada_hasil
        global dt_slm_value
        global db_slm_value, count_starting, count_get_data
        try:
            if flag_play:
                if(count_starting > 0):
                    count_starting -= 1
                if(count_get_data > 0):
                    count_get_data -= 1
                elif(count_get_data <= 0):
                    flag_play = False
                    slm_ada_hasil = True
                    Clock.unschedule(self.regular_get_data_slm)
                    tutup_stream_mic()
                    return
                try:
                    rms_amplitude = baca_rms_maks_mic()
                    sound_level_db = konversi_ke_db(rms_amplitude)
                    dt_slm_value = max(dt_slm_value, sound_level_db)

                except Exception as audio_err:
                    print(f"Audio reading error: {audio_err}, membuka ulang stream mic...")
                    try:
                        buka_stream_mic()
                    except Exception as reopen_err:
                        print(f"Gagal membuka ulang stream mic: {reopen_err}")

        except Exception as e:
            toast_msg = f'error get data: {e}'
            print(toast_msg)    

    def regular_get_data_wtm(self, dt):
        global flag_play, dt_wtm_value, count_starting, count_get_data, wtm_device
        global wtm_arr_val_ref, wtm_arr_data_ref

        try:
            if not flag_play:
                Clock.unschedule(self.regular_get_data_wtm)
                return
            if count_starting > 0:
                count_starting -= 1
                return  
            if count_get_data > 0:
                count_get_data -= 1
            else: 
                flag_play = False
                Clock.unschedule(self.regular_get_data_wtm)
                return

            if not (wtm_device and wtm_device.is_open):
                toast("Koneksi WTM terputus.")
                flag_play = False
                Clock.unschedule(self.regular_get_data_wtm)
                return

            line = wtm_device.readline().decode('utf-8').strip()
            
            data_bersih = ""
            if "Parsing data penting:" in line:
                data_bersih = line.split("Parsing data penting:")[1].strip()
            elif line:
                data_bersih = line

            if data_bersih:
                arr_data_masuk = np.array(data_bersih.split())
                panjang_data_masuk = len(arr_data_masuk)
                
                match_found = False
                if wtm_arr_val_ref is not None and wtm_arr_data_ref is not None:
                    for i in range(len(wtm_arr_val_ref)):
                        baris_referensi = wtm_arr_data_ref[i]
                        if len(baris_referensi) >= panjang_data_masuk:
                            subset_referensi = baris_referensi[:panjang_data_masuk]
                            
                            if np.array_equal(arr_data_masuk, subset_referensi):
                                dt_wtm_value = float(wtm_arr_val_ref[i])
                                match_found = True
                                break 
                
        except Exception as e:
            toast(f"Error get data WTM: {e}", duration=4)
            print(f"ERROR di regular_get_data_wtm: {e}")
            flag_play = False
            Clock.unschedule(self.regular_get_data_wtm)

    def load_wtm_reference_data(self):
        global wtm_arr_val_ref, wtm_arr_data_ref

        if wtm_arr_val_ref is not None:
            return

        CSV_PATH = os.path.join(application_path, 'data', 'sample_data_wtm.csv')
        if not os.path.exists(CSV_PATH):
            toast(f"ERROR: File referensi WTM tidak ditemukan!", duration=4)
            return

        try:
            toast("Memuat file referensi WTM...")
            arr_ref = np.genfromtxt(CSV_PATH, delimiter=";", dtype=str, skip_header=1, encoding='utf-8')
            wtm_arr_val_ref = arr_ref[:, 0]
            wtm_arr_data_ref = arr_ref[:, 1:]
            toast(f"File referensi WTM berhasil dimuat.")
        except Exception as e:
            toast(f"Gagal memuat CSV WTM: {e}", duration=4)
            print(f"ERROR saat memuat CSV WTM: {e}")

    def exec_start_slm(self):
        """Buka layar SLM dalam keadaan siap. Pengukuran baru dimulai saat tombol MULAI ditekan."""
        if not flag_play:
            self.manager.current = 'screen_slm'

    def exec_start_wtm(self):
        global flag_play
        if not flag_play:
            Clock.schedule_interval(self.regular_get_data_wtm, GET_DATA_INTERVAL)
            self.manager.current = 'screen_wtm'
            flag_play = True

    def exec_logout(self):
        global dt_user

        dt_user = ""
        self.screen_manager.current = 'screen_login'

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Error Navigate to Home Screen: {e}'
            toast(toast_msg)        

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast(f"Anda sudah login sebagai {dt_user}")

        except Exception as e:
            toast_msg = f'Error Navigate to Login Screen: {e}'
            toast(toast_msg)    

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Error Navigate to Main Screen: {e}'
            toast(toast_msg)   

class ScreenMenu(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenMenu, self).__init__(**kwargs)
        Clock.schedule_once(lambda dt: isi_header_footer(self), 1)

    def on_enter(self):
        """HANYA mengisi label informasi kendaraan."""
        global dt_no_antrian, dt_no_pol, dt_no_uji, dt_nama, dt_jenis_kendaraan
        global dt_merk, dt_type, dt_jbb, dt_bahan_bakar, dt_warna
        
        try:
            self.ids.lb_no_antri.text = str(dt_no_antrian)
            self.ids.lb_no_pol.text = str(dt_no_pol)
            self.ids.lb_no_uji.text = str(dt_no_uji)
            self.ids.lb_merk.text = str(dt_merk)
            self.ids.lb_type.text = str(dt_type)
            self.ids.lb_jns_kend.text = str(dt_jenis_kendaraan)
            self.ids.lb_jbb.text = str(dt_jbb)
            # self.ids.lb_brt_ksg.text = "-"
            # self.ids.lb_sts_uji.text = str(dt_sts_uji)
            self.ids.lb_bhn_bkr.text = str(dt_bahan_bakar)
            self.ids.lb_warna.text = str(dt_warna)
            self.ids.lb_test_result.text = ""
        except Exception as e:
            print(f"Error saat update label di ScreenMenu: {e}")
            toast("Gagal memuat data kendaraan ke menu.")

    def exec_start_slm(self):
        """Memberi perintah ke ScreenMain untuk memulai tes SLM."""
        screen_main = self.manager.get_screen('screen_main')
        screen_main.exec_start_slm()
        
    def exec_start_wtm(self):
        """Memberi perintah ke ScreenMain untuk memulai tes WTM."""
        screen_main = self.manager.get_screen('screen_main')
        screen_main.exec_start_wtm()

    def exec_navigate_main(self):
        """Kembali ke layar utama (daftar antrian)."""
        self.manager.current = 'screen_main'
            
class ScreenSLM(MDScreen):        
    def __init__(self, **kwargs):
        super(ScreenSLM, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 2)

    def delayed_init(self, dt):
        isi_header_footer(self)

    def reset_data(self):
        global db_slm_value, count_starting, count_get_data, dt_slm_value

        count_starting = COUNT_STARTING
        count_get_data = COUNT_ACQUISITION
        dt_slm_value = 0.0
        db_slm_value = np.array([0.0])

    def on_enter(self, *args):
        """Layar SLM dibuka dalam keadaan siap; pengukuran menunggu tombol MULAI."""
        global slm_ada_hasil
        if flag_play:
            return
        self.reset_data()
        slm_ada_hasil = False
        self._tampilkan_siap()

    def _tampilkan_siap(self):
        self.ids.lb_test_subtitle.text = "SIAP MENGUKUR"
        self.ids.lb_sound.text = "-"
        self.ids.lb_test_result.text = ""
        self.ids.lb_info.text = (f"Tekan tombol MULAI, lalu bunyikan klakson setelah hitung mundur selesai.\n"
                                 f"Ambang batas kebisingan klakson {STANDARD_MIN_SLM} dB hingga {STANDARD_MAX_SLM} dB.")

    def exec_start(self):
        """Tombol MULAI / ULANGI: hitung mundur lalu ukur."""
        global flag_play, slm_ada_hasil
        if flag_play:
            return
        if not flag_slm_stat:
            toast("Mic SLM tidak terhubung (SLM Offline). Periksa mic terlebih dahulu.", duration=4)
            return
        screen_main = self.screen_manager.get_screen('screen_main')
        try:
            self.reset_data()
            slm_ada_hasil = False
            Clock.unschedule(screen_main.regular_get_data_slm)
            buka_stream_mic()
            Clock.schedule_interval(screen_main.regular_get_data_slm, GET_DATA_INTERVAL)
            flag_play = True
            self.ids.lb_test_subtitle.text = "MEMULAI PENGUKURAN"
            self.ids.lb_sound.text = str(COUNT_STARTING)
            self.ids.lb_info.text = "Silahkan Nyalakan Klakson Kendaraan"
        except Exception as e:
            flag_play = False
            tutup_stream_mic()
            toast(f"Error memulai pengukuran SLM: {e}", duration=4)

    def exec_reload(self):
        """Ulangi pengukuran (sama dengan MULAI)."""
        self.exec_start()

    def exec_save(self):
        global mydb, dt_slm_flag, dt_slm_value, dt_slm_user, dt_slm_post, dt_no_antrian

        if flag_play or not slm_ada_hasil:
            toast("Belum ada hasil pengukuran. Tekan MULAI terlebih dahulu.")
            return
        try:
            toast("Menyimpan hasil SLM...")
            self.screen_manager.get_screen('screen_main').exec_reload_database()
            
            self.ids.bt_save.disabled = True
            mycursor = mydb.cursor(buffered=True)
            sql = f"UPDATE {TB_DATA} SET slm_flag = %s, slm_value = %s, slm_user = %s, slm_post = %s WHERE noantrian = %s"
            sql_slm_flag = (1 if dt_slm_flag == "Lulus" else 0)
            dt_slm_post = str(time.strftime("%Y/%m/%d %H:%M:%S", time.localtime()))
            sql_val = (sql_slm_flag, float(dt_slm_value), dt_slm_user, dt_slm_post, dt_no_antrian)

            print(f"DEBUG SAVE | Nilai yang akan disimpan: {sql_val}") 
            mycursor.execute(sql, sql_val)
            mydb.commit()
            toast("Hasil SLM berhasil disimpan!", duration=3)
            tutup_stream_mic()
            self.exec_navigate_menu()
            
        except Exception as e:
            print(f" KESALAHAN SPESIFIK SAAT MENYIMPAN SLM: {e}")
            toast(f"ERROR: {e}", duration=5)
            self.ids.bt_save.disabled = False

    def exec_navigate_menu(self):
        global flag_play, slm_ada_hasil
        try:
            # Hentikan pengukuran yang mungkin masih berjalan, supaya timer tidak dobel saat MULAI berikutnya
            Clock.unschedule(self.screen_manager.get_screen('screen_main').regular_get_data_slm)
            tutup_stream_mic()
            self.reset_data()
            flag_play = False
            slm_ada_hasil = False
            self.manager.current = 'screen_menu'
        except Exception as e:
            toast(f"ERROR kembali ke menu: {e}", duration=4)



class ScreenWTM(MDScreen):        
    def __init__(self, **kwargs):
        super(ScreenWTM, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 2)

    def delayed_init(self, dt):
        isi_header_footer(self)

    def exec_start(self):
        global flag_play
        global count_starting, count_get_data

        screen_main = self.screen_manager.get_screen('screen_main')

        count_starting = COUNT_STARTING
        count_get_data = COUNT_ACQUISITION

        if(not flag_play):
            Clock.schedule_interval(screen_main.regular_get_data_wtm, GET_DATA_INTERVAL)
            flag_play = True

    def exec_reload(self):
        global flag_play
        global count_starting, count_get_data, dt_wtm_value

        screen_main = self.screen_manager.get_screen('screen_main')

        count_starting = COUNT_STARTING
        count_get_data = COUNT_ACQUISITION
        dt_wtm_value = 0
        self.ids.bt_reload.disabled = True
        self.ids.lb_window_tint.text = "..."

        if(not flag_play):
            Clock.schedule_interval(screen_main.regular_get_data_wtm, GET_DATA_INTERVAL)
            flag_play = True

    def exec_save(self):
        global mydb, dt_wtm_flag, dt_wtm_value, dt_wtm_user, dt_wtm_post, dt_no_antrian

        try:
            self.screen_manager.get_screen('screen_main').exec_reload_database()
            self.ids.bt_save.disabled = True
            mycursor = mydb.cursor(buffered=True)
            
            sql = f"UPDATE {TB_DATA} SET wtm_flag = %s, wtm_value = %s, wtm_user = %s, wtm_post = %s WHERE noantrian = %s"
            sql_wtm_flag = (1 if dt_wtm_flag == "Lulus" else 0)
            dt_wtm_post = str(time.strftime("%Y/%m/%d %H:%M:%S", time.localtime()))
            safe_wtm_value = float(str(dt_wtm_value).replace(',', '.'))
            sql_val = (sql_wtm_flag, safe_wtm_value, dt_wtm_user, dt_wtm_post, dt_no_antrian)

            print(f"DEBUG SAVE WTM | Nilai yang akan disimpan: {sql_val}") 
            
            mycursor.execute(sql, sql_val)
            mydb.commit()
            toast("Hasil WTM berhasil disimpan!", duration=3)
            self.exec_navigate_menu()
            
        except Exception as e:
            print(f"KESALAHAN SPESIFIK SAAT MENYIMPAN WTM: {e}")
            toast(f"ERROR: {e}", duration=5)
            self.ids.bt_save.disabled = False

    def exec_navigate_menu(self):
        global flag_play      
        global count_starting, count_get_data
        try:
            flag_play = False  
            self.screen_manager.current = 'screen_menu'
        except Exception as e:
            toast(f"Error navigating to menu: {e}")

class ScreenCalibrationSLM(MDScreen):
    """Kalibrasi Sound Level Meter: bandingkan RMS mic dengan Sound Level Meter acuan."""
    def __init__(self, **kwargs):
        super(ScreenCalibrationSLM, self).__init__(**kwargs)
        self.calibration_data = []   # list (rms, db_acuan)
        self.live_event = None
        Clock.schedule_once(self.delayed_init, 1)

    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def on_enter(self, *args):
        if flag_play:
            toast("Pengujian SLM sedang berjalan, kalibrasi belum bisa dibuka.")
            Clock.schedule_once(lambda dt: self.exec_navigate_main(), 0)
            return
        try:
            buka_stream_mic()
        except Exception as e:
            toast(f"Gagal membuka mic: {e}", duration=4)
            Logger.error(f"{self.name}: Gagal membuka mic, {e}")
            return
        try:
            nama_mic = audio.get_device_info_by_index(mic_index)['name'] if mic_index is not None else audio.get_default_input_device_info()['name']
        except Exception:
            nama_mic = "-"
        self.ids.lb_mic_name.text = f"Mic: {nama_mic}"
        self._update_info_kalibrasi_aktif()
        self.live_event = Clock.schedule_interval(self._update_live, 0.2)

    def on_leave(self, *args):
        if self.live_event:
            self.live_event.cancel()
            self.live_event = None
        tutup_stream_mic()

    def _rms_rata_rata(self):
        data = list(mic_rms_terakhir)
        if len(data) < 5:
            return None, None
        return float(np.mean(data)), float(np.max(data))

    def _update_info_kalibrasi_aktif(self):
        rentang = f"{min(cal_db_values):.1f} - {max(cal_db_values):.1f} dB"
        self.ids.lb_cal_info.text = f"Kalibrasi aktif: {len(cal_rms_values)} titik ({rentang})"

    def _update_live(self, dt):
        rms_rata, rms_puncak = self._rms_rata_rata()
        if rms_rata is None:
            return
        self.ids.lb_live_db.text = f"{konversi_ke_db(rms_rata):.1f}"
        self.ids.lb_live_rms.text = f"RMS Mentah (rata-rata 1 detik): [b]{rms_rata:.4f}[/b]"
        self.ids.lb_live_peak.text = f"RMS Puncak (1 detik): [b]{rms_puncak:.4f}[/b]"

    def _tampilkan_log(self):
        baris = [f"Data-{i+1}: RMS {rms:.4f}  ->  {db:.1f} dB" for i, (rms, db) in enumerate(self.calibration_data)]
        self.ids.data_log.text = "\n".join(baris)

    def add_data_point(self):
        teks = self.ids.tx_ref_db.text.strip().replace(',', '.')
        try:
            db_acuan = float(teks)
        except ValueError:
            toast("Nilai dB dari alat acuan harus berupa angka!")
            return
        if not (20 <= db_acuan <= 150):
            toast("Nilai dB di luar rentang wajar (20 - 150 dB).")
            return
        rms_rata, _ = self._rms_rata_rata()
        if rms_rata is None:
            toast("Mic belum terbaca, tunggu sebentar.")
            return
        if rms_rata < 0.001:
            toast("Suara terlalu pelan / mic tidak menangkap suara.")
            return
        self.calibration_data.append((rms_rata, db_acuan))
        self._tampilkan_log()
        self.ids.tx_ref_db.text = ""
        toast(f"Data ke-{len(self.calibration_data)} ditambahkan (RMS {rms_rata:.4f} = {db_acuan:.1f} dB).")

    def clear_data(self):
        self.calibration_data = []
        self.ids.data_log.text = ""
        self.ids.tx_ref_db.text = ""
        self.ids.lb_result.text = "Hasil: -"
        toast("Data dibersihkan.")

    def calculate_and_save(self):
        if len(self.calibration_data) < 3:
            toast("Data tidak cukup! Kumpulkan minimal 3 titik dengan level suara berbeda.")
            return
        data = sorted(self.calibration_data)
        rms = [d[0] for d in data]
        db = [d[1] for d in data]
        if len(set(round(x, 4) for x in rms)) < 3:
            toast("Nilai RMS terlalu mirip. Gunakan level suara yang berbeda-beda.")
            return
        try:
            model = buat_model_kalibrasi(rms, db)
            # Pastikan kurva naik di rentang data (suara lebih keras = dB lebih besar)
            uji = np.linspace(min(rms), max(rms), 50)
            if np.any(np.diff(model(uji)) <= 0):
                toast("Hasil kalibrasi tidak konsisten (kurva tidak naik). Periksa / ulangi data.", duration=5)
                return
            galat_maks = float(np.max(np.abs(model(np.array(rms)) - np.array(db))))

            simpan_kalibrasi_slm_ke_config(rms, db)
            terapkan_kalibrasi(rms, db)
            self._update_info_kalibrasi_aktif()
            self.ids.lb_result.text = f"Hasil: [b]{len(rms)} titik[/b], selisih maks [b]{galat_maks:.1f} dB[/b] (disimpan)"
            toast("Kalibrasi SLM baru berhasil disimpan!", duration=3)
            Logger.info(f"{self.name}: Kalibrasi SLM disimpan, {len(rms)} titik, galat maks {galat_maks:.2f} dB")
        except PermissionError:
            toast("Gagal menyimpan: izin ditolak. Coba jalankan sebagai administrator.")
        except Exception as e:
            toast(f"Gagal menghitung atau menyimpan: {e}")
            Logger.error(f"{self.name}: Gagal kalkulasi/simpan kalibrasi SLM - {e}")

    def exec_navigate_main(self):
        self.manager.current = 'screen_main'

class RootScreen(ScreenManager):
    pass             

# ------------------------------------------------------------------
# Logo perusahaan (pengganti logo TRB) diambil dari database: web_sistem.logo_company (MEDIUMBLOB).
# Disimpan sebagai cache di %LOCALAPPDATA% supaya tetap tampil saat database tidak bisa diakses.
# Kalau database & cache tidak ada, pakai logo bawaan assets/images/logo-trb.png.
# ------------------------------------------------------------------
LOGO_COMPANY_DEFAULT = 'assets/images/logo-trb.png'
LOGO_COMPANY_CACHE_DIR = os.path.join(os.getenv('LOCALAPPDATA') or application_path, 'VIIMS-LampSoundWindow', 'logo')

def _logo_image_ext(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if data[:3] == b'\xff\xd8\xff':
        return '.jpg'
    return None

def get_cached_logo_company():
    """Path logo cache terbaru, atau None kalau belum ada."""
    try:
        files = [os.path.join(LOGO_COMPANY_CACHE_DIR, f) for f in os.listdir(LOGO_COMPANY_CACHE_DIR)
                 if f.startswith('logo_company_')]
        return max(files, key=os.path.getmtime) if files else None
    except OSError:
        return None

def fetch_logo_company():
    """Ambil logo dari database lalu simpan ke cache. Return path file, atau None kalau gagal/kosong."""
    conn = None
    try:
        conn = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, connection_timeout=5)
        cursor = conn.cursor()
        cursor.execute("SELECT logo_company FROM web_sistem WHERE logo_company IS NOT NULL ORDER BY id LIMIT 1")
        row = cursor.fetchone()
        if not row or not row[0]:
            Logger.info("Logo: web_sistem.logo_company kosong, pakai logo bawaan.")
            return None
        data = bytes(row[0])
        ext = _logo_image_ext(data)
        if ext is None:
            Logger.warning("Logo: isi web_sistem.logo_company bukan PNG/JPG, diabaikan.")
            return None

        # Nama file memakai hash isi gambar: kalau logo di database diganti, path berubah
        # sehingga Kivy tidak menampilkan gambar lama dari cache-nya.
        os.makedirs(LOGO_COMPANY_CACHE_DIR, exist_ok=True)
        path = os.path.join(LOGO_COMPANY_CACHE_DIR, f"logo_company_{hashlib.md5(data).hexdigest()[:12]}{ext}")
        if not os.path.exists(path):
            tmp = path + '.tmp'
            with open(tmp, 'wb') as f:
                f.write(data)
            os.replace(tmp, path)
        os.utime(path, None)
        for f in os.listdir(LOGO_COMPANY_CACHE_DIR):
            old = os.path.join(LOGO_COMPANY_CACHE_DIR, f)
            if f.startswith('logo_company_') and old != path:
                try:
                    os.remove(old)
                except OSError:
                    pass
        return path
    except Exception as e:
        Logger.warning(f"Logo: gagal ambil logo dari database ({e}), pakai cache/bawaan.")
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

class HeadSoundWindowMeterApp(MDApp):
    # Dipakai di semua file .kv: source: app.logo_company
    logo_company = StringProperty(LOGO_COMPANY_DEFAULT)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        Window.bind(on_resize=self.on_window_resize)

    def build(self):
        global window_size_x, window_size_y
        self.theme_cls.colors = colors
        self.theme_cls.primary_palette = "Gray"
        self.theme_cls.accent_palette = "Blue"
        self.theme_cls.theme_style = "Light"
        self.icon = 'assets/images/logo-hlslwt-app.png'

        # Tampilkan logo cache dulu (kalau ada), lalu perbarui dari database di background
        # supaya aplikasi tidak menunggu koneksi database saat dibuka.
        self.logo_company = get_cached_logo_company() or LOGO_COMPANY_DEFAULT
        threading.Thread(target=self._load_logo_company, daemon=True).start()
        window_size_y = Window.size[0]
        window_size_x = Window.size[1]
        self.set_dynamic_fonts(Window.size)

        LabelBase.register(
            name="Orbitron-Regular",
            fn_regular="assets/fonts/Orbitron-Regular.ttf")
        
        LabelBase.register(
            name="Draco",
            fn_regular="assets/fonts/Draco.otf")        

        LabelBase.register(
            name="Recharge",
            fn_regular="assets/fonts/Recharge.otf") 
        
        theme_font_styles.append('H1')
        self.theme_cls.font_styles["H1"] = [
            "Orbitron-Regular", 64, False, 0.15]       

        theme_font_styles.append('H2')
        self.theme_cls.font_styles["H2"] = [
            "Orbitron-Regular", 32, False, 0.15] 
        
        theme_font_styles.append('H4')
        self.theme_cls.font_styles["H4"] = [
            "Recharge", 30, False, 0.15] 

        theme_font_styles.append('H5')
        self.theme_cls.font_styles["H5"] = [
            "Recharge", 20, False, 0.15] 

        theme_font_styles.append('H6')
        self.theme_cls.font_styles["H6"] = [
            "Recharge", 16, False, 0.15] 

        theme_font_styles.append('Subtitle1')
        self.theme_cls.font_styles["Subtitle1"] = [
            "Recharge", 11, False, 0.15] 

        theme_font_styles.append('Body1')
        self.theme_cls.font_styles["Body1"] = [
            "Recharge", 10, False, 0.15] 
        
        theme_font_styles.append('Button')
        self.theme_cls.font_styles["Button"] = [
            "Recharge", 9, False, 0.15] 

        theme_font_styles.append('Caption')
        self.theme_cls.font_styles["Caption"] = [
            "Recharge", 8, False, 0.15]       
        
        Window.fullscreen = 'auto'
        Builder.load_file('main.kv')
        return RootScreen()

    def _load_logo_company(self):
        path = fetch_logo_company()
        if path:
            Clock.schedule_once(lambda dt: setattr(self, 'logo_company', path))

    def on_window_resize(self, window, width, height):
        Logger.info(f"Window size: {width}x{height}")
        self.set_dynamic_fonts((width, height))
        self.refresh_all_fonts()

    def refresh_all_fonts(self):
        # Refresh fonts for all screens in the ScreenManager
        if hasattr(self, 'root') and hasattr(self.root, 'screens'):
            for screen in self.root.screens:
                self.refresh_fonts(screen)

    def refresh_fonts(self, widget):
        from kivymd.uix.label import MDLabel
        if isinstance(widget, MDLabel):
            original_style = widget.font_style
            temp_style = "Body1" if original_style != "Body1" else "H6"
            widget.font_style = temp_style
            widget.font_style = original_style
        if hasattr(widget, 'children'):
            for child in widget.children:
                self.refresh_fonts(child)

    def set_dynamic_fonts(self, size):
        try:
            screen_size_x = Window.system_size[0]
            screen_size_y = Window.system_size[1]
        except AttributeError:
            screen_size_x = Window._get_system_size()[0]
            screen_size_y = Window._get_system_size()[1]
        font_size_l = np.array([64, 32, 30, 20, 16, 11, 10, 9, 8])
        scale = min(screen_size_x / 1920, screen_size_y / 1080)
        font_size = np.round(font_size_l * scale, 0)
        Logger.info(f"Font resized: {font_size_l} to {font_size}")
        self.theme_cls.font_styles["H1"] = [
            "Orbitron-Regular", font_size[0], False, 0.15]
        self.theme_cls.font_styles["H2"] = [
            "Orbitron-Regular", font_size[1], False, 0.15]
        self.theme_cls.font_styles["H4"] = [
            "Recharge", font_size[2], False, 0.15]
        self.theme_cls.font_styles["H5"] = [
            "Recharge", font_size[3], False, 0.15]
        self.theme_cls.font_styles["H6"] = [
            "Recharge", font_size[4], False, 0.15]
        self.theme_cls.font_styles["Subtitle1"] = [
            "Recharge", font_size[5], False, 0.15]
        self.theme_cls.font_styles["Body1"] = [
            "Recharge", font_size[6], False, 0.15]
        self.theme_cls.font_styles["Button"] = [
            "Recharge", font_size[7], False, 0.15]
        self.theme_cls.font_styles["Caption"] = [
            "Recharge", font_size[8], False, 0.15]       

        if hasattr(self, 'root'):
            self.refresh_fonts(self.root)

if __name__ == '__main__':
    HeadSoundWindowMeterApp().run()