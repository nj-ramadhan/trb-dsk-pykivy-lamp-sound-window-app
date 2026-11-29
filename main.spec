# -*- mode: python ; coding: utf-8 -*-

block_cipher = None
from kivy_deps import sdl2, glew
from kivymd import hooks_path as kivymd_hooks_path
from PyInstaller.utils.hooks import collect_data_files
import os, glob, mysql

# Ekstensi C mysql-connector mencari DLL plugin autentikasi (mysql_native_password.dll, dll.)
# di <folder _mysql_connector>/mysql/vendor/plugin, jadi folder itu harus ikut dibundel.
mysql_vendor_plugin = os.path.join(os.path.dirname(mysql.__path__[0] if hasattr(mysql, '__path__') else mysql.__file__), 'mysql', 'vendor', 'plugin')
# Hanya plugin yang dipakai server (mysql_native_password); plugin lain (kerberos, ldap, oci, ...) tidak perlu.
mysql_plugin_binaries = [(f, 'mysql/vendor/plugin') for f in glob.glob(os.path.join(mysql_vendor_plugin, 'mysql_native_password.dll'))]

a = Analysis(['main.py'],
             pathex=[],
             binaries=mysql_plugin_binaries,
             datas=[('main.kv', '.'), ('screen_home.kv', '.'), ('screen_login.kv', '.'), ('screen_main.kv', '.'),
                     ('screen_menu.kv', '.'), ('screen_slm.kv', '.'), ('screen_wtm.kv', '.'), ('screen_calibration_slm.kv', '.'),
                     ('config.ini', '.'), ('./assets/images/*.png', 'assets/images'), ('./assets/images/*.jpg', 'assets/images'),
                     ('./assets/images/*.ico', 'assets/images'),
                     ('./assets/fonts/*.ttf', 'assets/fonts'), ('./assets/fonts/*.otf', 'assets/fonts'),
                     ('./data/*.csv', 'data'),]
                    + collect_data_files('escpos'),
             hiddenimports=['mysql.connector.locales.eng', 'mysql.connector.locales.eng.client_error',
                            # plugin autentikasi MySQL dimuat dinamis, harus disertakan manual
                            'mysql.connector.plugins.mysql_native_password',
                            'mysql.connector.plugins.caching_sha2_password',
                            'mysql.connector.plugins.sha256_password',
                            'mysql.connector.plugins.mysql_clear_password'],
             hookspath=[kivymd_hooks_path],
             runtime_hooks=[],
             # OpenCV tidak dipakai lagi sejak fitur HLM dihapus (hemat ~37 MB, supaya exe < 100 MB untuk GitHub)
             excludes=['cv2'],
             win_no_prefer_redirects=False,
             win_private_assemblies=False,
             cipher=block_cipher,
             noarchive=False)
pyz = PYZ(a.pure, a.zipped_data,
             cipher=block_cipher)
exe = EXE(pyz,
          a.scripts,
          a.binaries,
          a.zipfiles,
          a.datas,
          *[Tree(p) for p in (sdl2.dep_bins + glew.dep_bins)],
          name='TRB-VIIMS-SoundWindowMeterApp-Pandeglang',
          debug=False,
          bootloader_ignore_signals=False,
          strip=False,
          upx=True,
          upx_exclude=[],
          runtime_tmpdir=None,
          console=True,
          icon='./assets/images/logo-hlslwt-app.ico' )
