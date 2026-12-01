# Mouse Jiggler for Omarchy

[Deutsch](README.de.md)

![Mouse Jiggler settings in the Omarchy bar](docs/overview.png)

Mouse Jiggler adds a mouse icon to the Omarchy bar. After a configurable period without mouse or keyboard input, it moves the pointer around a square. A complete round takes about four seconds and returns the pointer to its starting position.

## Install

The plugin needs Omarchy Shell, a Lua-enabled Hyprland Wayland session with virtual-pointer support, and Python 3. Version 1.0.4 was checked with Omarchy 4.5.0 and Hyprland 0.56.2. Run the installer from an unlocked Omarchy session. Cloning the private repository requires GitHub access to it.

```sh
git clone https://github.com/MarioBinder/mbinder.mouse-jiggler.git
cd mbinder.mouse-jiggler
python3 install.py
```

The installer validates the plugin, copies it to `~/.config/omarchy/plugins/mbinder.mouse-jiggler`, and enables the widget in the right section of the bar. It uses Omarchy's default configuration paths and backs up the existing plugin and bar configuration under `~/.local/state/mouse-jiggler/backups/`.

## Use

Click the mouse icon to open the panel. Set a wait of 0.1 to 240 minutes and a square size of 10 to 2,000 logical desktop pixels. The defaults are one minute and 200 pixels.

- **Start** saves the settings and arms the jiggler. A new round runs after each full period without input.
- **Stop** ends the current round and turns the jiggler off. Right-clicking the bar icon does the same.
- **Test once** runs one square after a three-second countdown.
- **Save** stores the settings for the next round.

Moving the mouse or typing during a round cancels the motion at the current position. A locked session pauses the jiggler. The wait starts again after unlocking. Settings survive a shell restart or a new login. Click **Start** again to arm the jiggler.

The movement stays on the monitor under the pointer. The panel reports when the square will not fit from the current position. If the Linux pointer is hidden during remote access, a ring shows its position for the duration of the round.

## Update or remove

Update the checkout and rerun the installer. Updating restarts Omarchy Shell and briefly reloads the bar and panels.

```sh
git pull --ff-only
python3 install.py
```

To stop and remove an enabled plugin, run:

```sh
python3 install.py --remove
```

## Checks

```sh
python3 -m unittest discover -s tests -v
node tests/test_safety.js
node tests/test_status.js
omarchy plugin validate plugin
```

Node.js is used only for the JavaScript checks. To inspect the running plugin, use `omarchy-shell mbinder.mouse-jiggler status`. It reports the current state and the result of the last round.
