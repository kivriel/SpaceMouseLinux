# 3D SpaceMouse Linux <small style="font-size: 56%">Rel. 1.0</small>

Welcome! If you’ve been trying to get your SpaceMouse working with Onshape on Linux, I know how frustrating that can be.

I spent a long time trying different drivers before I finally built one with help from ChatGPT. It works very well for me, and I hope it will for you too.

In this guide, I’ll walk you through the same steps I used on my Linux Mint PC. First, we’ll install the driver and check that the monitor responds when you move the cap. Then we’ll set up your browser and try moving a model in Onshape. You won’t need to write any code or use GitHub.

Merry Christmas and Happy New Year!

**Hans Leirvik**<br>
Norway, 23 December 2026

## Before you begin

[Download the installer for Linux Mint (.deb)](https://github.com/kivriel/SpaceMouseLinux/releases/download/v1.0/3d-spacemouse-linux_1.0_amd64.deb) or use the file you already downloaded. You do not need the source code.

For Linux Mint 22.x on 64-bit Intel or AMD PCs.

**Tested hardware** — We have only tested the **3Dconnexion SpaceMouse Pro** connected by USB (046d:c62b). The driver looks for this exact USB ID. Other models and wireless connections have not been tested.

**Tested browsers** — Hans verified 3D navigation in Brave, Firefox and Chromium on Linux Mint 22.3. Switching between Brave and Firefox also worked. These tests cover navigation with the device above. Some optional commands still need testing.

## Install and test

1. For a GitHub release, choose **3d-spacemouse-linux_1.0_amd64.deb** under **Assets**. The source archives are for developers.
2. Double-click the **.deb** file. Choose **Install** and enter your Linux password if asked.
3. Plug in your SpaceMouse. If it was already connected, unplug it and plug it back in.
4. Open **3D Space Mouse Monitor** from the Mint menu. Move the cap. The bars should move.
5. Follow the setup assistant or choose **Onshape setup**. Reopen the assistant or this guide from **Help**.

## Use Onshape

Select your browser in **Onshape setup**. Repeat setup separately in each browser. Click **Copy setup address**, paste it into the browser address bar and press Enter.

### Brave

1. Open `brave://extensions`, enable **Developer mode** and click **Load unpacked**.
2. Click **Copy extension folder path** in the monitor. In the folder chooser press **Ctrl+L**, **Ctrl+V**, then Enter. Choose **Select** if prompted.
3. Check that **3D Space Mouse for Onshape** is enabled. If already installed from the same folder, use the reload icon.

### Firefox

1. Open `about:debugging#/runtime/this-firefox`. Choose **This Firefox → Load Temporary Add-on…**.
2. Click **Copy manifest file path** in the monitor. In the file chooser press **Ctrl+L**, **Ctrl+V**, then Enter. Select **manifest.json** if prompted.
3. Look for **3D Space Mouse for Onshape** under **Temporary Extensions**. Repeat after every Firefox restart. USB debugging can stay off.

### Chromium

1. Open `chrome://extensions`, enable **Developer mode** and click **Load unpacked**.
2. Click **Copy extension folder path** in the monitor. In the folder chooser press **Ctrl+L**, **Ctrl+V**, then Enter. Choose **Select** if prompted.
3. Check that **3D Space Mouse for Onshape** is enabled. Allow access to apps on this device when **cad.onshape.com** asks. See Troubleshooting below if you previously blocked it.

All three browsers use the same files. The installed extension folder is `/usr/lib/spacemouse3d/onshape/brave`. Firefox uses the **manifest.json** inside it.

### Verify the local connection

1. Wait for **Running** in **Onshape setup**. Click the button to open **https://127.51.68.120:8181/** in your selected browser. If necessary, paste the address into that browser.
2. A warning may appear because the driver signs its own certificate. Choose **Advanced** and **View certificate**, or open the certificate beside the address. In Firefox, widen the window if the fingerprint ends in three dots.
3. Check the exact address and compare the entire **certificate SHA-256** fingerprint with the one in the monitor. Ignore spaces, colons and letter case. Do not use the public key or SHA-1 value. Stop if you cannot verify a match.
4. Only after a match, return to the warning and continue to the local address. Never apply this exception to cad.onshape.com. If the status page opened directly, continue below.
5. A short JSON status page should appear. Leave it open in a separate tab. It shows a snapshot each time you reload it.

### Test a model

Open a 3D model in Onshape. Wait for edits to finish saving. Press **Ctrl+F5**, wait for the model to load, click inside the 3D view and move the cap. Try panning, zooming and rotating. With the default settings, **FIT** frames the model.

## Troubleshooting

### The monitor shows no movement

Unplug the SpaceMouse and reconnect it directly to a USB port after installation. Check the model name on the underside against the photos below. Open **Raw data** and move the cap. If the bars move, the monitor can read the device. If they move only in Raw data, open **Settings… → Sensitivity** and check that the speeds are above zero. **Restore defaults** resets movement without changing button assignments.

### The monitor works but the model does not move

**Chromium** — During our test the monitor worked, but Chromium blocked Onshape from communicating with the local driver. Changing one site permission restored navigation.

1. Paste `chrome://settings/content/siteDetails?site=https%3A%2F%2Fcad.onshape.com` into Chromium’s address bar. Check the page is for **cad.onshape.com**.
2. Scroll down to **Apps on your device** (Norwegian **Apper på enheten**). If blocked, choose **Allow** for this site. Leave **Local network** and **Automatic downloads** at their defaults.
3. Return to the model, press **Ctrl+F5** and click in the 3D view.

**Brave** — Check the site permission **Apps on your device**. During our test this was already enabled. Opening the local status page in Brave, returning to the model and pressing **Ctrl+F5** restored navigation.

**Firefox** — Check the temporary extension is still listed. After restarting Firefox, load it again and refresh the model.

### Brave shows “Not secure” on cad.onshape.com

During our Brave test, **Security → Overview** showed a valid certificate for **https://cad.onshape.com** under **Main origin**. The driver at **https://127.51.68.120:8181** appeared under **Non-secure origins**. Brave flagged the page because it loaded active content from the local service with a self-signed certificate. The browser exception lets it connect, but does not make the certificate trusted. The Linux keyring only keeps the certificate and private key for reuse.

This is separate from the **Apps on your device** permission. Do not disable browser security or accept an exception for Onshape itself. To investigate, press **F12**, open **Security** and reload the model with the panel open. Compare the main and non-secure origins. Check the local fingerprint as described above. If the main site has a certificate error, an unexpected address appears, or the fingerprint does not match, stop. Avoid entering sensitive information while a warning is present.

### Read the status page

| Field | What to check |
| --- | --- |
| device | true means the bridge opened the SpaceMouse. If false, reconnect the USB cable. |
| reports | Move the cap and refresh the status page. The count should increase. |
| clients | Zero is normal before opening a model. If it stays zero with a model open, check the extension, certificate and site permissions. |
| focus | Can be false while reading the status page. Click the model to give Onshape focus. |
| frames | Move the model and refresh the status page. An increasing count indicates camera activity. |

If the page will not open, return to **Onshape setup** and check for **Running**.

### Local certificate

The bridge creates a self-signed certificate for the local address. **Linux keyring** means the certificate and private key are saved together in your desktop keyring under **3D Space Mouse Monitor - Onshape TLS**. The bridge reuses them for up to a year and renews the certificate at startup when less than a day remains. **This session only** means the next start will create a new certificate.

The app leaves browser trust settings unchanged. Each browser may ask you to verify the certificate again. Always check the current fingerprint. Settings exports never include the private key. Removing the package leaves the keyring entry in place. You can remove that entry in **Passwords and Keys** after closing the bridge.

You can close the monitor. Open **Onshape setup** again after signing in or if the bridge stops after about 24 hours.

## Recognize the SpaceMouse Pro

These photos show the device used for testing. The **FIT** button is at the lower right. Check the underside for the **SpaceMouse Pro** model name.

| Top view | Underside |
| :---: | :---: |
| <img src="docs/spacemouse-pro-top.jpg" height="280" alt="SpaceMouse Pro with the FIT button at the lower right"> | <img src="docs/spacemouse-pro-base.jpg" height="280" alt="SpaceMouse Pro model name on the underside"> |

## Assign a button

1. In **Buttons…**, press a physical button to highlight its row. Click the current action.
2. Choose a category and an action, for example **Rotation → Roll left → Roll left 45°**. Hover for help.
3. Click **Save changes**, then click the Onshape view to test it. **FIT** can also be reassigned.

Choose **Unassigned** to disable a button. **Restore defaults** takes effect when saved.
For your own shortcut, use **Keyboard Shortcuts → Record shortcut**. For up to four shortcuts in order, use **Custom Commands → Record sequence**.

## Adjust sensitivity

Open **Settings… → Sensitivity**. Try **Overall speed** at 75% for slower movement. Changes save automatically. Click the 3D view in Onshape to test them while keeping Settings open. Select **Profile** in the monitor to see adjusted movement.

- **Pan speed** controls sideways and vertical movement (X and Z). **Zoom speed** controls Y. **Rotation speed** controls Rx, Ry and Rz.
- **Dead zone** ignores small movements near the center. Start at 10 and raise it if the model drifts. Moving this slider sets all six axes.
- Expand **Individual axes** to fine-tune speed, dead zone or direction. **Invert** reverses one axis. **Mixed** means the dead zones differ.
- **Effective** shows the combined speed, up to 1000%. For example, 50% overall and 80% zoom give 40% on Y when that axis is at 100%. Set a speed to 0% to disable that motion.
- **Undo changes** restores movement settings from when you opened Settings or last imported a file. **Restore defaults** resets movement only. Both keep button assignments.

## Save and transfer settings

Open **Settings… → Import & export** to see the exact file location. **Raw data** shows the original movement and button numbers. **Profile** shows adjusted movement and assigned actions. Both views leave Onshape using your saved settings.

1. Choose **Export settings…** and save a separate **.json** file somewhere you can find it. Export first if you want to keep your current setup.
2. On the same PC or another PC, choose **Import settings…** and select the file. Review all 15 buttons and six axes. Check shortcuts such as Delete carefully.
3. Choose **Replace settings** to apply the entire file, or **Cancel** to keep your setup. Invalid files leave your settings unchanged. The running 1.0 bridge picks up saved changes automatically.

The monitor reads older exports with all four speed sliders at 100%. New exports use format version 2 and require the updated monitor. The file contains button actions, shortcut sequences, sensitivity, dead zones and axis directions. It contains no certificates, account details or CAD documents. The app does not upload it. A folder you choose may be synced by another program.

### Where files are stored

- **Installed app** — Open your home folder, press **Ctrl+H** to show hidden folders and look in **.config → spacemouse3d → settings.json**. If you set XDG_CONFIG_HOME, the path is $XDG_CONFIG_HOME/spacemouse3d/settings.json.
- **Git checkout** — The file is konfigurasjon/settings-USER_ID.local.json in the project folder. USER_ID is your numeric Linux user ID. Git ignores this file. A synced project folder can sync it.
- **First use** — Until you change sensitivity, save buttons or import, the app uses standard.conf and any earlier buttons.json (buttons-USER_ID.local.json in a checkout). The older file stays untouched. Saving creates or replaces the personal file with owner-only permissions. Package upgrades and removal leave personal files and exports in place.

The installed app remembers your setup step in **setup-progress.json** beside **settings.json**. This file is separate from exported settings.

## Upgrading

After upgrading, sign out and back in when convenient to restart the local service. Open **Onshape setup** and verify the certificate. Reload the extension in Brave, Firefox or Chromium, then refresh your document. Check that the extension shows version 1.0. If you switched from a source checkout to the package, use the installed extension folder and keep only one copy enabled. Test commands such as Delete in a disposable document first.

## Getting help

Open **Help → Troubleshooting** for the offline guide. **Help → Setup assistant** lets you repeat setup. If the problem persists, [search existing issues](https://github.com/kivriel/SpaceMouseLinux/issues) before opening a new one. Include your Linux Mint version, browser, device model, and which step failed. Keep CAD designs, document links, account details and private keys out of public reports.

## Free and open source

The original release is free of charge. You may use, modify and redistribute the program code, including commercially, under the [zlib License](LICENSE). Keep the licence notice in source distributions and clearly mark modified source versions. The software is provided as is, without warranty. Download packages from a source you trust.

Developed by Hans Leirvik · December 2026 · With assistance from ChatGPT (GPT-6.3 Astra).

Contact: [software@capiro.no](mailto:software@capiro.no)

*A Christmas gift to Onshape users on Linux.*
