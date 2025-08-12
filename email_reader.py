# email_reader.py
import imaplib
import email
import re
import os
import socket
from datetime import datetime, timedelta

def get_imap_server(email_address):
    """Return the correct IMAP server for known providers."""
    email_lower = email_address.lower()
    
    if "gmail.com" in email_lower:
        return "imap.gmail.com", 993
    elif "outlook.com" in email_lower or "hotmail.com" in email_lower or "live.com" in email_lower:
        return "outlook.office365.com", 993
    elif "yahoo.com" in email_lower:
        return "imap.mail.yahoo.com", 993
    elif "umt.edu.pk" in email_lower:
        # UMT might use different servers, let's try common possibilities
        possible_servers = [
            ("mail.umt.edu.pk", 993),
            ("imap.gmail.com", 993),  # Many universities use Gmail
            ("outlook.office365.com", 993),  # Or Office365
            ("mail.umt.edu.pk", 143),  # Non-SSL fallback
            ("webmail.umt.edu.pk", 993),
            ("email.umt.edu.pk", 993),
        ]
        return test_imap_servers(email_address, possible_servers)
    else:
        # Generic fallback - try multiple possibilities
        domain = email_address.split("@")[1]
        possible_servers = [
            (f"imap.{domain}", 993),
            (f"mail.{domain}", 993),
            (f"imap.gmail.com", 993),  # Many use Gmail
            (f"outlook.office365.com", 993),  # Or Office365
            (f"imap.{domain}", 143),  # Non-SSL fallback
            (f"mail.{domain}", 143),
        ]
        return test_imap_servers(email_address, possible_servers)

def test_imap_servers(email_address, server_list):
    """Test multiple IMAP servers and return the first working one."""
    print(f"[🔍] Testing IMAP servers for {email_address}...")
    
    for server, port in server_list:
        try:
            print(f"[📡] Testing {server}:{port}...")
            
            # Test basic connectivity first
            sock = socket.create_connection((server, port), timeout=5)
            sock.close()
            print(f"[✅] Can reach {server}:{port}")
            return server, port
            
        except (socket.gaierror, socket.timeout, ConnectionRefusedError) as e:
            print(f"[❌] {server}:{port} failed: {type(e).__name__}")
            continue
    
    # If no server works, return the first one (will fail later with better error)
    print(f"[⚠️] No servers reachable, using {server_list[0][0]}:{server_list[0][1]} as fallback")
    return server_list[0]

def connect_to_imap(email_user, email_pass, server, port):
    """Establish IMAP connection with error handling."""
    try:
        if port == 993:
            print(f"[🔐] Connecting with SSL to {server}:{port}...")
            mail = imaplib.IMAP4_SSL(server, port)
        else:
            print(f"[🔓] Connecting without SSL to {server}:{port}...")
            mail = imaplib.IMAP4(server, port)
        
        print(f"[🔑] Attempting login for {email_user}...")
        mail.login(email_user, email_pass)
        print(f"[✅] Successfully logged in!")
        return mail
        
    except imaplib.IMAP4.error as e:
        error_msg = str(e).lower()
        if "authentication failed" in error_msg:
            print(f"[❌] Authentication failed. Check your credentials or enable 2FA app passwords")
        elif "login disabled" in error_msg:
            print(f"[❌] IMAP login disabled. Enable IMAP in your email settings")
        else:
            print(f"[❌] IMAP error: {e}")
        return None
    except Exception as e:
        print(f"[❌] Connection error: {e}")
        return None

def fetch_teams_link():
    """Main function to fetch Teams meeting link from email."""
    email_user = os.getenv("UNIVERSITY_EMAIL")
    email_pass = os.getenv("EMAIL_PASSWORD")

    if not email_user or not email_pass:
        print("[❌] Missing UNIVERSITY_EMAIL or EMAIL_PASSWORD in .env")
        return None

    try:
        # Get IMAP server settings
        server, port = get_imap_server(email_user)
        print(f"[📧] Using IMAP server: {server}:{port}")
        
        # Connect to email server
        mail = connect_to_imap(email_user, email_pass, server, port)
        if not mail:
            return None
        
        # Select inbox
        print("[📥] Selecting inbox...")
        mail.select("inbox")

        # Search for recent emails
        since_date = (datetime.now() - timedelta(days=2)).strftime("%d-%b-%Y")
        print(f"[🔍] Searching emails since {since_date}...")
        
        result, data = mail.search(None, f'(SINCE "{since_date}")')
        if result != "OK":
            print("[❌] Failed to search mailbox.")
            mail.logout()
            return None

        mail_ids = data[0].split()
        print(f"[📨] Found {len(mail_ids)} recent emails to check...")

        teams_link = None
        checked_count = 0
        
        # Check emails (latest first)
        for num in reversed(mail_ids):
            try:
                result, msg_data = mail.fetch(num, "(RFC822)")
                if result != "OK":
                    continue

                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", "").lower()
                
                print(f"[📄] Checking: {subject[:50]}... from {sender[:30]}...")
                checked_count += 1
                
                # Look for Teams-related emails
                if any(keyword in subject for keyword in [
                    "microsoft teams", "teams meeting", "teams invitation", 
                    "join microsoft teams", "meeting invitation", "class",
                    "lecture", "session"
                ]) or any(keyword in sender for keyword in [
                    "teams", "microsoft", "noreply"
                ]):
                    
                    print(f"[🎯] Found potential Teams email: {subject[:60]}")
                    
                    # Extract Teams link from email body
                    link = extract_teams_link_from_message(msg)
                    if link:
                        teams_link = link
                        print(f"[✅] Found Teams link: {link[:60]}...")
                        break
                
                # Don't check too many emails to avoid timeouts
                if checked_count >= 20:
                    break
                    
            except Exception as e:
                print(f"[⚠️] Error processing email: {e}")
                continue

        mail.logout()
        
        if not teams_link:
            print("[📭] No Teams link found in recent emails.")
            print("[💡] Tips:")
            print("    - Check if you have recent Teams meeting invitations")
            print("    - Make sure UNIVERSITY_EMAIL is correct")
            print("    - Try increasing the search timeframe")
        
        return teams_link

    except Exception as e:
        print(f"[❌] Unexpected error: {e}")
        return None

def extract_teams_link_from_message(msg):
    """Extract Teams meeting link from email message."""
    teams_patterns = [
        r"https://teams\.microsoft\.com/l/meetup-join/[^\s\)]+",
        r"https://teams\.microsoft\.com/[^\s\)]+",
        r"https://.*\.teams\.microsoft\.com/[^\s\)]+",
        r"https://teams\.live\.com/[^\s\)]+",
    ]
    
    # Check all parts of the email
    for part in msg.walk():
        if part.get_content_type() in ["text/plain", "text/html"]:
            try:
                body = part.get_payload(decode=True).decode(errors="ignore")
                
                # Try each pattern
                for pattern in teams_patterns:
                    matches = re.findall(pattern, body)
                    for match in matches:
                        # Clean up the URL (remove trailing punctuation)
                        clean_url = re.sub(r'[>\"\'\)]+$', '', match)
                        if len(clean_url) > 30:  # Valid Teams URLs are long
                            return clean_url
                            
            except Exception as e:
                continue
    
    return None

# For backward compatibility
def fetch_teams_link_with_credentials(email, password):
    """Fetch Teams link with explicit credentials (for testing)."""
    import os
    # Temporarily set environment variables
    original_email = os.getenv("UNIVERSITY_EMAIL")
    original_pass = os.getenv("EMAIL_PASSWORD")
    
    os.environ["UNIVERSITY_EMAIL"] = email
    os.environ["EMAIL_PASSWORD"] = password
    
    try:
        result = fetch_teams_link()
    finally:
        # Restore original values
        if original_email:
            os.environ["UNIVERSITY_EMAIL"] = original_email
        if original_pass:
            os.environ["EMAIL_PASSWORD"] = original_pass
    
    return result

if __name__ == "__main__":
    # Test the function
    print("🧪 Testing email reader...")
    link = fetch_teams_link()
    if link:
        print(f"✅ Success: {link}")
    else:
        print("❌ No link found")