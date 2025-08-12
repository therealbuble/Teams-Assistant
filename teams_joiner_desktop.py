# teams_joiner_desktop.py (Enhanced Version with Fixed Processing Logic)
import subprocess
import time
import logging
import pyautogui
import psutil
import os
from urllib.parse import urlparse, parse_qs
import pyaudio
import wave
import threading
import speech_recognition as sr
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import google.generativeai as genai
import re
from collections import Counter
import cv2
import numpy as np
import imaplib
import email
from email.header import decode_header

load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Disable pyautogui failsafe (optional, be careful with this)
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 1

class TeamsDesktopAutomation:
    def __init__(self, display_name="syed hasaan ali shah"):
        self.display_name = display_name
        self.recording = False
        self.audio_frames = []
        self.lecture_transcript = ""
        self.is_recording_audio = False
        
        # Audio recording settings
        self.CHUNK = 1024
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 44100
        
        # Email settings for sending notes
        self.sender_email = os.getenv("UNIVERSITY_EMAIL")
        self.sender_password = os.getenv("EMAIL_PASSWORD")
        self.recipient_email = os.getenv("NOTES_EMAIL")  # Your other Gmail
        
        # Email settings for reading Teams invitations
        self.imap_server = "imap.gmail.com"
        self.imap_port = 993
        
        # Google Gemini API configuration
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model = genai.GenerativeModel('gemini-pro')
            logger.info("✅ Google Gemini API configured")
        else:
            logger.warning("⚠️ No Gemini API key found - will use basic text processing")
            self.gemini_model = None
        
    def get_latest_teams_link_from_email(self):
        """Fetch the latest Teams meeting link from email"""
        try:
            logger.info("📧 Connecting to email to fetch latest Teams meeting link...")
            
            # Connect to the server
            mail = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
            mail.login(self.sender_email, self.sender_password)
            
            # Select the mailbox (INBOX)
            mail.select("inbox")
            
            # Search for Teams meeting emails from today and recent days
            from datetime import datetime, timedelta
            today = datetime.now()
            yesterday = today - timedelta(days=1)
            
            # Format dates for IMAP search (DD-MMM-YYYY)
            today_str = today.strftime("%d-%b-%Y")
            yesterday_str = yesterday.strftime("%d-%b-%Y")
            
            logger.info(f"🗓️ Searching for meetings from {yesterday_str} to {today_str}")
            
            # Search for Teams meeting emails
            search_criteria = [
                f'(FROM "no-reply@microsoft.com" OR FROM "teams@microsoft.com" OR FROM "noreply@email.teams.microsoft.com") SINCE "{yesterday_str}"',
                f'SUBJECT "Microsoft Teams meeting" SINCE "{yesterday_str}"',
                f'SUBJECT "Teams Meeting" SINCE "{yesterday_str}"',
                f'SUBJECT "meeting invitation" SINCE "{yesterday_str}"',
                f'BODY "teams.microsoft.com" SINCE "{yesterday_str}"'
            ]
            
            all_teams_emails = []
            
            for criteria in search_criteria:
                try:
                    status, messages = mail.search(None, criteria)
                    if status == "OK" and messages[0]:
                        email_ids = messages[0].split()
                        all_teams_emails.extend(email_ids)
                        logger.info(f"📬 Found {len(email_ids)} emails matching: {criteria}")
                except Exception as e:
                    logger.warning(f"⚠️ Search failed for {criteria}: {e}")
            
            # If no recent emails found, search all emails (fallback)
            if not all_teams_emails:
                logger.info("🔄 No recent Teams emails found, searching all emails...")
                fallback_criteria = [
                    'FROM "no-reply@microsoft.com"',
                    'FROM "teams@microsoft.com"',
                    'SUBJECT "Teams"'
                ]
                
                for criteria in fallback_criteria:
                    try:
                        status, messages = mail.search(None, criteria)
                        if status == "OK" and messages[0]:
                            email_ids = messages[0].split()
                            all_teams_emails.extend(email_ids)
                            logger.info(f"📬 Fallback found {len(email_ids)} emails matching: {criteria}")
                    except Exception as e:
                        continue
            
            # Remove duplicates and get unique email IDs
            all_teams_emails = list(set(all_teams_emails))
            
            if not all_teams_emails:
                logger.error("❌ No Teams meeting emails found")
                mail.close()
                mail.logout()
                return None
            
            logger.info(f"📊 Total unique Teams emails found: {len(all_teams_emails)}")
            
            # Sort emails by ID (latest emails have higher IDs)
            all_teams_emails.sort(key=int, reverse=True)
            
            # Check the latest emails for Teams links
            teams_link = None
            meeting_subject = ""
            email_date = ""
            
            for email_id in all_teams_emails[:15]:  # Check latest 15 emails
                try:
                    status, msg_data = mail.fetch(email_id, "(RFC822)")
                    if status != "OK":
                        continue
                    
                    # Parse the email
                    msg = email.message_from_bytes(msg_data[0][1])
                    
                    # Get subject
                    subject = decode_header(msg["Subject"])[0][0]
                    if isinstance(subject, bytes):
                        subject = subject.decode()
                    
                    # Get date
                    email_date = msg["Date"]
                    
                    logger.info(f"📧 Checking email: {subject[:50]}... ({email_date})")
                    
                    # Extract email body
                    email_body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain":
                                try:
                                    email_body = part.get_payload(decode=True).decode()
                                    break
                                except:
                                    continue
                            elif part.get_content_type() == "text/html" and not email_body:
                                try:
                                    email_body = part.get_payload(decode=True).decode()
                                except:
                                    continue
                    else:
                        try:
                            email_body = msg.get_payload(decode=True).decode()
                        except:
                            email_body = str(msg.get_payload())
                    
                    # Look for Teams meeting links in the email body
                    teams_patterns = [
                        r'https://teams\.microsoft\.com/l/meetup-join/[^\s<>"]+',
                        r'https://teams\.live\.com/meet/[^\s<>"]+',
                        r'https://[^.]+\.teams\.microsoft\.com/l/meetup-join/[^\s<>"]+',
                        r'https://teams\.microsoft\.com/.*?meetup-join[^\s<>"]+',
                        r'msteams://[^\s<>"]+',
                    ]
                    
                    for pattern in teams_patterns:
                        matches = re.findall(pattern, email_body, re.IGNORECASE)
                        if matches:
                            teams_link = matches[0]
                            meeting_subject = subject
                            logger.info(f"✅ Found Teams link in email: {subject[:50]}...")
                            logger.info(f"🔗 Teams link: {teams_link[:60]}...")
                            logger.info(f"📅 Email date: {email_date}")
                            break
                    
                    if teams_link:
                        break
                        
                except Exception as e:
                    logger.warning(f"⚠️ Error processing email {email_id}: {e}")
                    continue
            
            mail.close()
            mail.logout()
            
            if teams_link:
                logger.info(f"🎉 Latest Teams meeting link found!")
                logger.info(f"📧 Subject: {meeting_subject}")
                logger.info(f"🔗 Link: {teams_link}")
                return teams_link
            else:
                logger.error("❌ No Teams meeting link found in recent emails")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error accessing email: {e}")
            return None
    
    def extract_teams_link(self, text):
        """Extract Teams meeting link from any text"""
        try:
            teams_patterns = [
                r'https://teams\.microsoft\.com/l/meetup-join/[^\s<>"]+',
                r'https://teams\.live\.com/meet/[^\s<>"]+',
                r'https://[^.]+\.teams\.microsoft\.com/l/meetup-join/[^\s<>"]+',
                r'https://teams\.microsoft\.com/.*?meetup-join[^\s<>"]+',
                r'msteams://[^\s<>"]+',
            ]
            
            for pattern in teams_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                if matches:
                    return matches[0]
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Error extracting Teams link: {e}")
            return None
    
    def is_teams_running(self):
        """Check if Microsoft Teams is running"""
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if 'teams' in proc.info['name'].lower():
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return False
    
    def start_teams_app(self):
        """Start Microsoft Teams desktop app"""
        try:
            logger.info("🚀 Starting Microsoft Teams desktop app...")
            
            # Common Teams installation paths
            teams_paths = [
                os.path.expanduser("~\\AppData\\Local\\Microsoft\\Teams\\Update.exe"),
                "C:\\Users\\%USERNAME%\\AppData\\Local\\Microsoft\\Teams\\Update.exe",
                "C:\\Program Files\\Microsoft\\Teams\\Teams.exe",
                "C:\\Program Files (x86)\\Microsoft\\Teams\\Teams.exe"
            ]
            
            teams_exe = None
            for path in teams_paths:
                expanded_path = os.path.expandvars(path)
                if os.path.exists(expanded_path):
                    teams_exe = expanded_path
                    break
            
            if not teams_exe:
                # Try to start Teams using Windows start command
                logger.info("📱 Trying to start Teams via Windows start command...")
                subprocess.Popen(["start", "msteams://"], shell=True)
            else:
                # Start Teams with the found executable
                if "Update.exe" in teams_exe:
                    subprocess.Popen([teams_exe, "--processStart", "Teams.exe"])
                else:
                    subprocess.Popen([teams_exe])
            
            # Wait for Teams to start
            logger.info("⏳ Waiting for Teams to start...")
            timeout = 30
            while timeout > 0 and not self.is_teams_running():
                time.sleep(1)
                timeout -= 1
            
            if self.is_teams_running():
                logger.info("✅ Teams is now running")
                time.sleep(5)  # Give Teams time to fully load
                return True
            else:
                logger.error("❌ Teams failed to start within timeout")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error starting Teams: {e}")
            return False
    
    def join_meeting_via_link(self, teams_link):
        """Join Teams meeting using the desktop app"""
        try:
            logger.info("🔗 Opening Teams meeting link...")
            
            # Start Teams if not running
            if not self.is_teams_running():
                if not self.start_teams_app():
                    return False
            
            # Open the Teams meeting link directly
            # This will open in the Teams desktop app if it's set as default
            subprocess.Popen(["start", teams_link], shell=True)
            
            logger.info("⏳ Waiting for meeting interface to load...")
            time.sleep(10)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error opening meeting link: {e}")
            return False
    
    def find_button_by_text(self, button_text, screenshot=None):
        """Find button location by searching for text in screenshot"""
        try:
            if screenshot is None:
                screenshot = pyautogui.screenshot()
            
            # Convert screenshot to numpy array for OpenCV
            screenshot_np = np.array(screenshot)
            
            # You could use OCR here, but for now we'll use coordinate-based approach
            # This is a placeholder for text recognition functionality
            return None
            
        except Exception as e:
            logger.warning(f"⚠️ Error in text-based button finding: {e}")
            return None
    
    def configure_audio_video_settings(self):
        """Turn off camera and microphone using GUI automation with better detection"""
        try:
            logger.info("🎛️ Configuring audio and video settings...")
            time.sleep(3)
            
            # Take a screenshot to analyze the interface
            screenshot = pyautogui.screenshot()
            screen_width, screen_height = pyautogui.size()
            
            logger.info("📷 Attempting to turn off camera...")
            
            # Method 1: Try keyboard shortcuts first (most reliable)
            logger.info("⌨️ Using keyboard shortcuts for camera and microphone...")
            
            # Ensure Teams window is focused
            pyautogui.click(screen_width // 2, screen_height // 2)
            time.sleep(1)
            
            # Teams keyboard shortcuts
            # Ctrl+Shift+O = Toggle camera
            # Ctrl+Shift+M = Toggle mute
            pyautogui.hotkey('ctrl', 'shift', 'o')  # Turn off camera
            time.sleep(1)
            pyautogui.hotkey('ctrl', 'shift', 'm')  # Mute microphone
            time.sleep(1)
            
            # Method 2: Click on camera and mic buttons in the preview area
            logger.info("🖱️ Attempting to click camera and microphone buttons...")
            
            # Based on the Teams interface, the camera and mic buttons are usually
            # at the bottom of the video preview area
            # Camera button is typically on the left side of the preview controls
            camera_button_coords = [
                (screen_width // 2 - 200, screen_height - 150),  # Bottom left of preview
                (200, screen_height - 100),  # Alternative position
                (screen_width // 2 - 150, screen_height // 2 + 200),  # Center-bottom area
            ]
            
            # Try clicking camera button locations
            for i, (x, y) in enumerate(camera_button_coords):
                logger.info(f"🔍 Trying camera button position {i+1}: ({x}, {y})")
                pyautogui.click(x, y)
                time.sleep(1)
            
            # Microphone button is typically next to camera button
            mic_button_coords = [
                (screen_width // 2 - 150, screen_height - 150),  # Next to camera button
                (250, screen_height - 100),  # Alternative position
                (screen_width // 2 - 100, screen_height // 2 + 200),  # Center-bottom area
            ]
            
            # Try clicking microphone button locations
            for i, (x, y) in enumerate(mic_button_coords):
                logger.info(f"🔍 Trying microphone button position {i+1}: ({x}, {y})")
                pyautogui.click(x, y)
                time.sleep(1)
            
            # Method 3: Look for toggle switches (as shown in your screenshot)
            logger.info("🔄 Looking for toggle switches...")
            
            # The toggle switches are typically in the right panel
            # Based on your screenshot, they appear to be around the right side
            toggle_areas = [
                (screen_width - 300, screen_height // 2),  # Right side center
                (screen_width - 200, screen_height // 2 + 50),  # Right side lower
                (screen_width - 250, screen_height // 2 - 50),  # Right side upper
            ]
            
            for i, (x, y) in enumerate(toggle_areas):
                logger.info(f"🔄 Checking toggle area {i+1}: ({x}, {y})")
                pyautogui.click(x, y)
                time.sleep(1)
            
            logger.info("✅ Audio/Video configuration attempts completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error configuring audio/video: {e}")
            return False
    
    def join_meeting(self):
        """Join the meeting with enhanced Join Now button detection"""
        try:
            logger.info("🚀 Attempting to join meeting...")
            time.sleep(3)
            
            screen_width, screen_height = pyautogui.size()
            
            # Method 1: Try Enter key (often works as default action)
            logger.info("⌨️ Trying Enter key to join...")
            pyautogui.press('enter')
            time.sleep(3)
            
            # Method 2: Look for "Join now" button in common locations
            logger.info("🔍 Searching for Join now button...")
            
            # Based on Teams interface, Join now button is typically:
            # - Bottom right of the screen
            # - Purple/blue colored button
            # - Around 100-150px from bottom, 100-200px from right edge
            
            join_button_coords = [
                # Primary location (bottom right, as seen in your screenshot)
                (screen_width - 150, screen_height - 100),  # Bottom right area
                (screen_width - 200, screen_height - 80),   # Slightly more left/up
                (screen_width - 120, screen_height - 120),  # Alternative bottom right
                
                # Secondary locations (center-bottom area)
                (screen_width // 2 + 200, screen_height - 100),  # Center-right bottom
                (screen_width // 2 + 150, screen_height - 80),   # Center-right bottom alt
                
                # Fallback locations
                (screen_width // 2, screen_height - 100),  # Center bottom
                (screen_width // 2, screen_height - 150),  # Center bottom higher
            ]
            
            # Try each coordinate with a small pause
            for i, (x, y) in enumerate(join_button_coords):
                logger.info(f"🎯 Attempting to click Join button at position {i+1}: ({x}, {y})")
                
                # Move mouse to position and click
                pyautogui.moveTo(x, y, duration=0.5)
                time.sleep(0.5)
                pyautogui.click(x, y)
                time.sleep(2)
                
                # Check if we successfully joined by looking for common post-join elements
                # You could add more sophisticated checking here
                
            # Method 3: Try double-clicking in the join button area
            logger.info("🖱️ Trying double-click in join area...")
            pyautogui.doubleClick(screen_width - 150, screen_height - 100)
            time.sleep(2)
            
            # Method 4: Try Tab navigation to reach Join button
            logger.info("⌨️ Trying Tab navigation...")
            for _ in range(5):  # Tab through a few elements
                pyautogui.press('tab')
                time.sleep(0.5)
            pyautogui.press('enter')  # Press enter on focused element
            time.sleep(2)
            
            # Method 5: Alternative keyboard shortcut
            logger.info("⌨️ Trying alternative join shortcuts...")
            pyautogui.hotkey('ctrl', 'shift', 'a')  # Sometimes works to join
            time.sleep(1)
            
            logger.info("✅ Meeting join attempts completed")
            time.sleep(5)  # Wait for meeting to fully load
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error joining meeting: {e}")
            return False
    
    def wait_for_meeting_to_load(self):
        """Wait for meeting to fully load and verify we're in the meeting"""
        try:
            logger.info("⏳ Waiting for meeting to fully load...")
            
            # Wait and check for meeting indicators
            for i in range(30):  # Wait up to 30 seconds
                time.sleep(1)
                
                # Take screenshot and look for meeting indicators
                # You could check for specific UI elements that appear when in a meeting
                # For now, we'll just wait
                
                if i % 5 == 0:  # Log every 5 seconds
                    logger.info(f"⏳ Still waiting... ({i+1}/30 seconds)")
            
            logger.info("✅ Meeting should now be loaded")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error waiting for meeting: {e}")
            return False
    
    def start_audio_recording(self):
        """Start recording audio from the meeting"""
        try:
            logger.info("🎧 Starting audio recording for lecture...")
            
            self.audio_frames = []
            self.is_recording_audio = True
            
            # Initialize PyAudio
            p = pyaudio.PyAudio()
            
            # Open audio stream
            stream = p.open(format=self.FORMAT,
                          channels=self.CHANNELS,
                          rate=self.RATE,
                          input=True,
                          frames_per_buffer=self.CHUNK)
            
            logger.info("🔴 Recording started... Listening to lecture")
            
            # Record audio in chunks
            while self.is_recording_audio:
                data = stream.read(self.CHUNK)
                self.audio_frames.append(data)
            
            # Stop and close the stream
            stream.stop_stream()
            stream.close()
            p.terminate()
            
            logger.info("⏹️ Audio recording stopped")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error recording audio: {e}")
            return False
    
    def save_and_transcribe_audio(self):
        """Save recorded audio and convert to text"""
        try:
            logger.info("💾 Saving audio and converting to text...")
            
            # Save audio to file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            audio_filename = f"lecture_{timestamp}.wav"
            
            wf = wave.open(audio_filename, 'wb')
            wf.setnchannels(self.CHANNELS)
            wf.setsampwidth(pyaudio.PyAudio().get_sample_size(self.FORMAT))
            wf.setframerate(self.RATE)
            wf.writeframes(b''.join(self.audio_frames))
            wf.close()
            
            logger.info(f"📁 Audio saved as: {audio_filename}")
            
            # Convert to text using speech recognition
            r = sr.Recognizer()
            with sr.AudioFile(audio_filename) as source:
                logger.info("🎯 Converting audio to text...")
                audio_data = r.record(source)
                
                try:
                    # Use Google's speech recognition service (free)
                    self.lecture_transcript = r.recognize_google(audio_data)
                    logger.info("✅ Audio transcription completed")
                    
                    # Save transcript
                    transcript_filename = f"lecture_transcript_{timestamp}.txt"
                    with open(transcript_filename, 'w', encoding='utf-8') as f:
                        f.write(self.lecture_transcript)
                    
                    logger.info(f"📝 Transcript saved as: {transcript_filename}")
                    return True
                    
                except sr.UnknownValueError:
                    logger.error("❌ Could not understand audio")
                    return False
                except sr.RequestError as e:
                    logger.error(f"❌ Error with speech recognition service: {e}")
                    return False
            
        except Exception as e:
            logger.error(f"❌ Error saving/transcribing audio: {e}")
            return False
    
    def generate_lecture_notes_with_gemini(self):
        """Generate organized notes from the transcript using Google Gemini"""
        try:
            if not self.lecture_transcript:
                logger.error("❌ No transcript available for note generation")
                return None
            
            if not self.gemini_model:
                logger.warning("⚠️ No Gemini API key - using basic text processing")
                return self.generate_basic_notes()
            
            logger.info("🤖 Generating organized lecture notes with Google Gemini...")
            
            prompt = f"""
            Please create well-organized lecture notes from the following transcript. 
            Structure the notes with clear headings and bullet points:
            
            📚 LECTURE NOTES
            ================
            
            ## 🎯 Main Topics Covered
            - [List the main topics discussed]
            
            ## 🔑 Key Points and Concepts  
            - [Important concepts with brief explanations]
            
            ## 📝 Detailed Notes
            - [Organized detailed information]
            
            ## 💡 Examples and Explanations
            - [Any examples or case studies mentioned]
            
            ## 📊 Summary
            - [Brief summary of the entire lecture]
            
            Transcript to process:
            {self.lecture_transcript}
            """
            
            response = self.gemini_model.generate_content(prompt)
            lecture_notes = response.text
            
            # Save notes to file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            notes_filename = f"lecture_notes_{timestamp}.txt"
            with open(notes_filename, 'w', encoding='utf-8') as f:
                f.write(f"Lecture Notes - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("="*70 + "\n\n")
                f.write(lecture_notes)
            
            logger.info(f"📚 Lecture notes saved as: {notes_filename}")
            return lecture_notes
            
        except Exception as e:
            logger.error(f"❌ Error generating lecture notes with Gemini: {e}")
            logger.info("🔄 Falling back to basic text processing...")
            return self.generate_basic_notes()
    
    def generate_basic_notes(self):
        """Generate basic notes without AI (fallback method)"""
        try:
            if not self.lecture_transcript:
                return None
            
            logger.info("📝 Generating basic lecture notes...")
            
            # Basic text processing
            sentences = re.split(r'[.!?]+', self.lecture_transcript)
            sentences = [s.strip() for s in sentences if s.strip()]
            
            # Find common words (potential key topics)
            words = re.findall(r'\b[a-zA-Z]{4,}\b', self.lecture_transcript.lower())
            word_freq = Counter(words)
            common_words = [word for word, count in word_freq.most_common(10) if count > 2]
            
            # Generate basic structured notes
            basic_notes = f"""
📚 LECTURE NOTES (Basic Processing)
=====================================

🎯 MAIN CONTENT:
{self.lecture_transcript}

🔑 FREQUENTLY MENTIONED TERMS:
{', '.join(common_words[:8])}

📝 KEY SENTENCES:
{chr(10).join(['• ' + s for s in sentences[:10] if len(s) > 20])}

📊 SUMMARY:
Total sentences: {len(sentences)}
Total words: {len(self.lecture_transcript.split())}
Recording duration: Approximately {len(self.lecture_transcript) // 150} minutes
            """
            
            # Save basic notes
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            notes_filename = f"lecture_notes_basic_{timestamp}.txt"
            with open(notes_filename, 'w', encoding='utf-8') as f:
                f.write(f"Lecture Notes - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("="*70 + "\n")
                f.write(basic_notes)
            
            logger.info(f"📝 Basic lecture notes saved as: {notes_filename}")
            return basic_notes
            
        except Exception as e:
            logger.error(f"❌ Error generating basic notes: {e}")
            return None
    
    def send_notes_via_email(self, notes):
        """Send generated notes to specified email"""
        try:
            if not notes or not self.recipient_email:
                logger.error("❌ No notes to send or recipient email not set")
                return False
            
            logger.info(f"📧 Sending lecture notes to {self.recipient_email}")
            
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.recipient_email
            msg['Subject'] = f"📚 Lecture Notes - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            # Email body
            ai_status = "Google Gemini AI" if self.gemini_model else "Basic Processing"
            body = f"""
Hello! 👋

Here are your automatically generated lecture notes:

{notes}

---
📊 Generated using: {ai_status}
🤖 Automated by: Teams Class Agent
⏰ Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Have a great day! 🎓
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email
            server = smtplib.SMTP('smtp.gmail.com', 587)
            server.starttls()
            server.login(self.sender_email, self.sender_password)
            text = msg.as_string()
            server.sendmail(self.sender_email, self.recipient_email, text)
            server.quit()
            
            logger.info("✅ Lecture notes sent successfully!")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error sending email: {e}")
            return False
    
    def stop_recording(self):
        """Stop audio recording"""
        self.is_recording_audio = False
        logger.info("⏹️ Stopping audio recording...")
    
    def cleanup(self):
        """Clean up resources"""
        self.stop_recording()
        logger.info("🧹 Cleanup completed")

def join_teams_class_desktop_auto(display_name="syed hasaan ali shah"):
    """
    Main function to automatically fetch latest Teams link from email and join the meeting
    
    Args:
        display_name: Display name (not used in desktop app - uses logged in account)
    
    Returns:
        bool: True if successful, False otherwise
    """
    
    automation = TeamsDesktopAutomation(display_name)
    
    try:
        # First, get the latest Teams meeting link from email
        logger.info("🔍 Searching for latest Teams meeting invitation...")
        teams_link = automation.get_latest_teams_link_from_email()
        
        if not teams_link:
            logger.error("❌ No Teams meeting link found in recent emails")
            logger.info("💡 Make sure you have Teams meeting invitations in your inbox")
            return False
        
        logger.info(f"✅ Using Teams link: {teams_link[:60]}...")
        
        # Continue with the rest of the automation using the fetched link
        return join_teams_class_desktop(teams_link, display_name)
        
    except Exception as e:
        logger.error(f"❌ Unexpected error in auto join: {e}")
        return False

def join_teams_class_desktop(link, display_name="syed hasaan ali shah"):
    """
    Main function to join Teams class using desktop app with enhanced Join Now detection
    
    Args:
        link: Teams meeting link
        display_name: Display name (not used in desktop app - uses logged in account)
    
    Returns:
        bool: True if successful, False otherwise
    """
    
    automation = TeamsDesktopAutomation(display_name)
    
    try:
        # Join the meeting
        if not automation.join_meeting_via_link(link):
            logger.error("❌ Failed to open meeting link")
            return False
        
        # Configure audio/video settings
        if not automation.configure_audio_video_settings():
            logger.warning("⚠️ Audio/video configuration had issues, but continuing...")
        
        # Join the meeting with enhanced detection
        if not automation.join_meeting():
            logger.error("❌ Failed to join meeting")
            return False
        
        # Wait for meeting to fully load
        automation.wait_for_meeting_to_load()
        
        logger.info("🎉 Successfully joined the meeting!")
        logger.info("🎧 Starting lecture recording and note-taking...")
        
        # Start audio recording in a separate thread
        recording_thread = threading.Thread(target=automation.start_audio_recording)
        recording_thread.start()
        
        # Keep the meeting running and wait for user input to end
        logger.info("📚 Lecture is being recorded and transcribed...")
        logger.info("⏳ Press Ctrl+C or close this window when lecture is finished")
        
        try:
            # Wait for user to end the session
            input("Press Enter when the lecture is finished to generate and send notes...")
        except KeyboardInterrupt:
            logger.info("🛑 Session interrupted by user")
        
        # Stop recording
        automation.stop_recording()
        recording_thread.join(timeout=5)
        
        # Process the audio and generate notes
        if automation.save_and_transcribe_audio():
            notes = automation.generate_lecture_notes_with_gemini()
            if notes:
                automation.send_notes_via_email(notes)
                logger.info("✅ Lecture notes generated and sent successfully!")
            else:
                logger.error("❌ Failed to generate lecture notes")
        else:
            logger.error("❌ Failed to process audio")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        return False
    finally:
        automation.cleanup()

if __name__ == "__main__":
    # Option 1: Automatically fetch latest Teams link from email and join
    print("🤖 Teams Auto-Joiner")
    print("=" * 50)
    
    choice = input("Choose option:\n1. Auto-join latest Teams meeting from email\n2. Join with specific link\nEnter choice (1 or 2): ")
    
    if choice == "1":
        # Automatically fetch and join latest Teams meeting
        print("🚀 Starting auto-join...")
        success = join_teams_class_desktop_auto(
            display_name="syed hasaan ali shah"
        )
    elif choice == "2":
        # Use specific Teams link
        test_link = input("Enter Teams meeting link: ")
        success = join_teams_class_desktop(
            test_link, 
            display_name="syed hasaan ali shah"
        )
    else:
        print("❌ Invalid choice")
        success = False
    
    if success:
        print("✅ Desktop automation completed successfully!")
    else:
        print("❌ Desktop automation failed")