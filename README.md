# V4 Lighting

Copy this entire folder to the other computer. The saved colors and settings
are in `profiles.json`. The Windows editor also uses `style.txt` to remember
the current effect.

## Windows

Use 64-bit Python 3.13 with Tcl/Tk, and keep Razer Synapse and Chroma running.
Open a terminal in this folder and run:

```powershell
py -3.13 -m pip install -r requirements-windows.txt
py -3.13 editor.pyw
```

Run only the second command on later launches. The editor starts the lighting
controller. To start the controller without opening the editor, run
`py -3.13 lighting.py`. For troubleshooting, look for `status.log` next to
`lighting.py`.

To use the included four-style preset in Razer Chroma Studio, import
`Razer Lighting - Four Styles.ChromaEffects` there.

## Linux with GNOME

Install OpenRazer and its Python client for your distribution. See
https://openrazer.github.io/. Run this command from the folder to install the
GNOME shortcuts and login startup and start the player:

```sh
python3 "Aurora Linux.py" --install-gnome-shortcuts
```

The Linux script supports the four base effects. Windows includes Water Drop
and Music Spectrum.

See `V4 Lighting Shortcuts.txt` for keyboard controls. Its Windows log path
refers to the original installation. This copy writes its log in this folder.
