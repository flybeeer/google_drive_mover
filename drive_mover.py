import os
import argparse
import pickle
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import hashlib
from googleapiclient.errors import HttpError
import socket
import time
import random


# If modifying these scopes, delete the file token.pickle.
SCOPES = ['https://www.googleapis.com/auth/drive.file']

def get_service():
    """Shows basic usage of the Drive v3 API.
    Prints the names and ids of the first 10 files the user has access to.
    """
    creds = None
    # The file token.pickle stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                print(f"Failed to refresh credentials: {e}")
                creds = None
                
        if not creds or not creds.valid:
            if not os.path.exists('credentials.json'):
                print("Error: credentials.json not found.")
                print("Please enable the Drive API and download credentials.json to this directory.")
                print("https://developers.google.com/drive/api/quickstart/python")
                return None
            
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
            
        # Save the credentials for the next run
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)

    service = build('drive', 'v3', credentials=creds)
    return service

def execute_with_retry(request, max_retries=5):
    """Executes an API request with exponential backoff retry for timeouts."""
    for n in range(max_retries):
        try:
            return request.execute()
        except (socket.timeout, ConnectionError) as e:
            print(f"Network error ({e}). Retrying {n+1}/{max_retries}...")
            time.sleep((2 ** n) + random.random())
        except HttpError as e:
            if e.resp.status in [500, 502, 503, 504]:
                print(f"API Error ({e.resp.status}). Retrying {n+1}/{max_retries}...")
                time.sleep((2 ** n) + random.random())
            else:
                raise e
        except Exception as e:
            # Check if it's a wrapped socket timeout
            if "timed out" in str(e).lower() or "connection" in str(e).lower():
                 print(f"Network error ({e}). Retrying {n+1}/{max_retries}...")
                 time.sleep((2 ** n) + random.random())
            else:
                raise e
    raise Exception("Max retries exceeded for request")

def calculate_md5(file_path):
    """Calculates info of a local file."""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def get_existing_file(service, name, parent_id=None):
    """Checks if a file exists on Drive and returns its metadata."""
    query = f"name = '{name}' and trashed = false and mimeType != 'application/vnd.google-apps.folder'"
    if parent_id:
        query += f" and '{parent_id}' in parents"
    
    results = execute_with_retry(service.files().list(
        q=query, pageSize=1, fields="files(id, md5Checksum, size)"))
    files = results.get('files', [])
    return files[0] if files else None

def get_existing_folder(service, name, parent_id=None):
    """Checks if a folder exists on Drive and returns its metadata."""
    query = f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    if parent_id:
        query += f" and '{parent_id}' in parents"
    
    results = execute_with_retry(service.files().list(
        q=query, pageSize=1, fields="files(id)"))
    files = results.get('files', [])
    return files[0] if files else None

def upload_file(service, file_path, folder_id=None, delete_after=False, overwrite=False):
    """Uploads a file to Google Drive."""
    file_name = os.path.basename(file_path)
    existing_file = get_existing_file(service, file_name, folder_id)

    if existing_file:
        local_size = str(os.path.getsize(file_path))
        remote_size = existing_file.get('size', '0')
        local_md5 = calculate_md5(file_path)
        remote_md5 = existing_file.get('md5Checksum')

        if local_size == remote_size:
            if local_md5 == remote_md5:
                print(f"File exists (identical): {file_name}. Skipping upload.")
                if delete_after:
                     try:
                        os.remove(file_path)
                        print(f"Successfully deleted local file: {file_path}")
                     except OSError as e:
                        print(f"Error deleting file: {e}")
                return
            
            print(f"File exists (same size, different content). Replacing {file_name}...")
            media = MediaFileUpload(file_path, resumable=True)
            file = execute_with_retry(service.files().update(fileId=existing_file.get('id'),
                                          media_body=media))
            print(f"Updated File ID: {file.get('id')}")
            
            if delete_after:
                try:
                    os.remove(file_path)
                    print(f"Successfully deleted local file: {file_path}")
                except OSError as e:
                    print(f"Error deleting file: {e}")
            return
        else:
            base_name, ext = os.path.splitext(file_name)
            new_file_name = f"{base_name}_{int(time.time())}{ext}"
            print(f"File exists (different size). Renaming to {new_file_name}...")
            
            file_metadata = {'name': new_file_name}
            if folder_id:
                file_metadata['parents'] = [folder_id]
            
            media = MediaFileUpload(file_path, resumable=True)
            file = execute_with_retry(service.files().create(body=file_metadata,
                                            media_body=media,
                                            fields='id'))
            print(f"Uploaded renamed File ID: {file.get('id')}")
            
            if delete_after:
                try:
                    os.remove(file_path)
                    print(f"Successfully deleted local file: {file_path}")
                except OSError as e:
                    print(f"Error deleting file: {e}")
            return

    # Normal upload (new file)
    file_metadata = {'name': file_name}
    if folder_id:
        file_metadata['parents'] = [folder_id]
    
    media = MediaFileUpload(file_path, resumable=True)
    
    print(f"Uploading {file_name}...")

    file = execute_with_retry(service.files().create(body=file_metadata,
                                    media_body=media,
                                    fields='id'))
    print(f"File ID: {file.get('id')}")

    if delete_after:
        try:
            os.remove(file_path)
            print(f"Successfully deleted local file: {file_path}")
        except OSError as e:
            print(f"Error deleting file: {e}")

def create_folder(service, name, parent_id=None):
    """Creates a folder on Google Drive and returns its ID."""
    file_metadata = {
        'name': name,
        'mimeType': 'application/vnd.google-apps.folder'
    }
    if parent_id:
        file_metadata['parents'] = [parent_id]
    

    
    file = execute_with_retry(service.files().create(body=file_metadata, fields='id'))
    print(f"Created folder: {name} (ID: {file.get('id')})")
    return file.get('id')

def upload_directory(service, path, parent_id=None, delete_after=False, overwrite=False):
    """Recursively uploads a directory to Google Drive."""
    folder_name = os.path.basename(path.rstrip(os.sep))
    
    existing_folder = get_existing_folder(service, folder_name, parent_id)
    if existing_folder:
        folder_id = existing_folder.get('id')
        print(f"Using existing folder: {folder_name} (ID: {folder_id})")
    else:
        folder_id = create_folder(service, folder_name, parent_id)
    
    for item in os.listdir(path):
        item_path = os.path.join(path, item)
        if os.path.isfile(item_path):
            upload_file(service, item_path, folder_id, delete_after, overwrite)
        elif os.path.isdir(item_path):
            upload_directory(service, item_path, folder_id, delete_after, overwrite)
    
    if delete_after:
        try:
            os.rmdir(path)
            print(f"Successfully deleted local folder: {path}")
        except OSError as e:
            print(f"Error deleting folder {path}: {e}")

def main():
    parser = argparse.ArgumentParser(description='Move files to Google Drive.')
    parser.add_argument('path', help='Path to file to upload')
    parser.add_argument('--folder', help='Destination folder ID (optional)', default=None)
    parser.add_argument('--delete', action='store_true', help='Delete local file after successful upload')
    parser.add_argument('--overwrite', action='store_true', help='Overwrite existing files if content differs')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.path):
        print(f"Error: File {args.path} not found.")
        return

    service = get_service()
    if service:
        if os.path.isdir(args.path):
            upload_directory(service, args.path, args.folder, args.delete, args.overwrite)
        else:
            upload_file(service, args.path, args.folder, args.delete, args.overwrite)

if __name__ == '__main__':
    main()
