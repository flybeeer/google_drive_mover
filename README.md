# Google Drive Files Mover

This script uploads files from your local machine to Google Drive.

## Setup

1.  **Install Dependencies**:
    ```bash
    python3 -m pip install -r requirements.txt
    ```

2.  **Credentials**:
    *   Place your `credentials.json` file in this directory.
    *   (This file is downloaded from the Google Cloud Console -> APIs & Services -> Credentials -> Create Credentials -> OAuth Client ID).

## Usage

```bash
python3 drive_mover.py <path_to_file>
# Example:
python3 drive_mover.py test.txt
```

## Troubleshooting: "App isn't verified" or "App is in testing mode"

If you see a screen saying **"Google hasn't verified this app"** or **"This app is currently being tested"**:

1.  Go to the [Google Cloud Console](https://console.cloud.google.com/apis/credentials/consent).
2.  Select your project.
3.  Go to **OAuth consent screen**.
4.  Under **Test users**, click **+ ADD USERS**.
5.  Enter your Google email address (the one you are trying to log in with).
6.  Click **Save**.

Now, run the script again. You should be able to proceed (you might see a warning screen where you have to click "Continue" or "Advanced" -> "Go to (App Name) (unsafe)").
