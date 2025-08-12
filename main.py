# main.py

import os
import sys
import logging
from datetime import datetime, timedelta
from dotenv import load_dotenv
import schedule
import time
import json

# Import your modules
try:
    from email_reader import fetch_teams_link
    from teams_joiner_desktop import join_teams_class_desktop
except ImportError as e:
    print(f"❌ Missing module: {e}")
    sys.exit(1)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('class_agent.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

class EnhancedClassAgentConfig:
    """Enhanced configuration class for the desktop Teams class agent"""
    
    def __init__(self):
        # University email credentials (for fetching Teams links)
        self.university_email = os.getenv("UNIVERSITY_EMAIL")
        self.email_password = os.getenv("EMAIL_PASSWORD")
        
        # Email for sending notes (your other Gmail)
        self.notes_email = os.getenv("NOTES_EMAIL")
        
        # Google Gemini API key for note generation
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        
        # Display name for Teams
        self.display_name = os.getenv("DISPLAY_NAME", "syed hasaan ali shah")
        
        # App settings
        self.max_retries = int(os.getenv("MAX_RETRIES", "3"))
        self.check_interval_minutes = int(os.getenv("CHECK_INTERVAL_MINUTES", "30"))
        
        # Validate required configurations
        self.validate_config()
    
    def validate_config(self):
        """Validate that required configurations are present"""
        required_vars = [
            ("UNIVERSITY_EMAIL", "for fetching Teams links"),
            ("EMAIL_PASSWORD", "for email access"),
            ("NOTES_EMAIL", "for sending generated notes"),
            ("GEMINI_API_KEY", "for generating lecture notes (optional)")
        ]
        
        missing_vars = []
        for var, purpose in required_vars:
            if not os.getenv(var):
                missing_vars.append(f"{var} ({purpose})")
        
        if missing_vars:
            logger.error(f"❌ Missing required environment variables:")
            for var in missing_vars:
                logger.error(f"  - {var}")
            logger.error("\nPlease add these to your .env file:")
            logger.error("  UNIVERSITY_EMAIL=your.university@email.com")
            logger.error("  EMAIL_PASSWORD=your_email_password")
            logger.error("  NOTES_EMAIL=your.notes@gmail.com")
            logger.error("  GEMINI_API_KEY=your_google_gemini_api_key")
            sys.exit(1)

class EnhancedClassAgent:
    """Enhanced class agent for automated Teams desktop app joining with note-taking"""
    
    def __init__(self, config: EnhancedClassAgentConfig):
        self.config = config
        self.session_data = self.load_session_data()
    
    def load_session_data(self):
        """Load session data from file"""
        try:
            with open('session_data.json', 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {"last_run": None, "lecture_count": 0}
    
    def save_session_data(self):
        """Save session data to file"""
        try:
            with open('session_data.json', 'w') as f:
                json.dump(self.session_data, f, indent=2)
        except Exception as e:
            logger.error(f"⚠️ Failed to save session data: {e}")
    
    def fetch_meeting_link(self):
        """Fetch Teams meeting link from email"""
        for attempt in range(self.config.max_retries):
            try:
                logger.info(f"🔍 Fetching Teams link (attempt {attempt + 1}/{self.config.max_retries})")
                
                link = fetch_teams_link()
                
                if link:
                    logger.info(f"✅ Successfully found Teams link: {link[:50]}...")
                    return link
                else:
                    logger.warning(f"⚠️ No link found on attempt {attempt + 1}")
                    
            except Exception as e:
                logger.error(f"❌ Error fetching link on attempt {attempt + 1}: {e}")
            
            if attempt < self.config.max_retries - 1:
                logger.info(f"⏳ Waiting 2 minutes before retry...")
                time.sleep(120)  # Wait 2 minutes before retry
        
        logger.error("❌ Failed to fetch Teams link after all attempts")
        return None
    
    def join_and_record_class(self, link):
        """Join the Teams class using desktop app and record lecture"""
        try:
            logger.info("🚀 Starting automated Teams desktop class joining and recording")
            logger.info(f"🔗 Processing link: {link[:60]}...")
            
            # Use the desktop Teams automation (ALWAYS join, no processing cache)
            success = join_teams_class_desktop(
                link=link,
                display_name=self.config.display_name
            )
            
            if success:
                logger.info("✅ Successfully completed class session with notes!")
                
                # Update lecture count
                self.session_data["lecture_count"] = self.session_data.get("lecture_count", 0) + 1
                
                self.save_session_data()
                return True
            else:
                logger.error("❌ Failed to complete class session")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error during class session: {e}")
            return False
    
    def run_single_check(self):
        """Run a single check for classes"""
        logger.info("=" * 70)
        logger.info(f"🔍 Starting enhanced class check at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("📚 This version includes: Teams desktop app + audio recording + AI notes + email")
        
        # Fetch meeting link
        link = self.fetch_meeting_link()
        if not link:
            logger.info("ℹ️ No class link found")
            return False
        
        # Join class and record lecture (ALWAYS attempt to join)
        success = self.join_and_record_class(link)
        if not success:
            return False
        
        self.session_data["last_run"] = datetime.now().isoformat()
        self.save_session_data()
        
        total_lectures = self.session_data.get("lecture_count", 0)
        logger.info("✅ Enhanced class session completed successfully")
        logger.info(f"📊 Total lectures processed: {total_lectures}")
        logger.info("📧 Notes have been automatically generated and emailed!")
        return True
    
    def run_single_check_force(self):
        """Run a single check for classes with force mode (ignore any caches)"""
        logger.info("=" * 70)
        logger.info(f"🔍 FORCE MODE: Starting enhanced class check at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("📚 This version includes: Teams desktop app + audio recording + AI notes + email")
        logger.info("🚀 FORCE MODE: Will join ANY meeting link found, ignoring previous processing")
        
        # Fetch meeting link
        link = self.fetch_meeting_link()
        if not link:
            logger.info("ℹ️ No class link found")
            return False
        
        # FORCE join class and record lecture (completely ignore any processing history)
        logger.info("🚀 FORCE MODE: Attempting to join meeting regardless of previous processing")
        success = self.join_and_record_class(link)
        if not success:
            return False
        
        self.session_data["last_run"] = datetime.now().isoformat()
        self.save_session_data()
        
        total_lectures = self.session_data.get("lecture_count", 0)
        logger.info("✅ Enhanced class session completed successfully")
        logger.info(f"📊 Total lectures processed: {total_lectures}")
        logger.info("📧 Notes have been automatically generated and emailed!")
        return True
    
    def schedule_checks(self):
        """Schedule periodic checks for classes"""
        logger.info(f"📅 Scheduling class checks every {self.config.check_interval_minutes} minutes")
        
        schedule.every(self.config.check_interval_minutes).minutes.do(self.run_single_check)
        
        # Schedule checks at common class times
        class_times = ["08:00", "10:00", "12:00", "14:00", "16:00"]
        for class_time in class_times:
            schedule.every().day.at(class_time).do(self.run_single_check)
        
        logger.info(f"⏰ Scheduled automatic checks at: {', '.join(class_times)}")
    
    def run_scheduler(self):
        """Run the scheduler continuously"""
        logger.info("🤖 Enhanced Class Agent started - monitoring for classes")
        logger.info("📚 Features: Desktop Teams + Audio Recording + AI Notes + Auto Email")
        logger.info(f"📧 Notes will be sent to: {self.config.notes_email}")
        
        while True:
            try:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
            except KeyboardInterrupt:
                logger.info("👋 Enhanced Class Agent stopped by user")
                break
            except Exception as e:
                logger.error(f"❌ Scheduler error: {e}")
                time.sleep(60)

def print_welcome_banner():
    """Print welcome banner with features"""
    print("🎓" + "="*68 + "🎓")
    print("🤖                    ENHANCED AI CLASS AGENT                      🤖")
    print("📚" + "="*68 + "📚")
    print("✨ NEW FEATURES:")
    print("  🖥️  Uses Teams Desktop App (with your logged-in account)")
    print("  🔇  Automatically mutes camera and microphone")
    print("  🎧  Records entire lecture audio")
    print("  📝  Generates AI-powered lecture notes")
    print("  📧  Automatically emails notes to your Gmail")
    print("  🔄  Processes multiple lectures automatically")
    print("📚" + "="*68 + "📚")
    print()

def main():
    """Main function"""
    print_welcome_banner()
    
    # Load configuration
    try:
        config = EnhancedClassAgentConfig()
    except SystemExit:
        return 1
    
    # Show configuration summary
    logger.info("⚙️ Configuration loaded:")
    logger.info(f"  📧 University Email: {config.university_email}")
    logger.info(f"  📮 Notes Email: {config.notes_email}")
    logger.info(f"  👤 Display Name: {config.display_name}")
    logger.info(f"  🔄 Check Interval: {config.check_interval_minutes} minutes")
    
    # Create enhanced agent
    agent = EnhancedClassAgent(config)
    
    # Check command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == "once":
            # Run once and exit
            logger.info("🚀 Running single class check with full automation...")
            success = agent.run_single_check()
            return 0 if success else 1
        elif sys.argv[1] == "force":
            # Run once with force mode (ignore any processing cache)
            logger.info("🚀 Running FORCE MODE - will join ANY meeting found...")
            success = agent.run_single_check_force()
            return 0 if success else 1
        elif sys.argv[1] == "schedule":
            # Run scheduler
            logger.info("📅 Starting continuous monitoring with full automation...")
            agent.schedule_checks()
            agent.run_scheduler()
            return 0
        elif sys.argv[1] == "test":
            # Test mode - check configuration and modules
            logger.info("🧪 Running test mode...")
            try:
                # Test email connection
                link = agent.fetch_meeting_link()
                if link:
                    logger.info("✅ Email connection and link fetching works!")
                    logger.info(f"📎 Found link: {link[:50]}...")
                else:
                    logger.info("ℹ️ No current meeting link found (this is normal)")
                
                # Test Gemini API
                import google.generativeai as genai
                genai.configure(api_key=config.gemini_api_key)
                try:
                    model = genai.GenerativeModel('gemini-pro')
                    response = model.generate_content("Test message")
                    logger.info("✅ Google Gemini API connection works!")
                except Exception as e:
                    logger.error(f"❌ Gemini API error: {e}")
                
                logger.info("🧪 Test mode completed")
                return 0
                
            except Exception as e:
                logger.error(f"❌ Test failed: {e}")
                return 1
        else:
            print("Usage: python main.py [once|force|schedule|test]")
            print("  once     - Run a single enhanced class session")
            print("  force    - Run FORCE MODE (ignore processing cache, join ANY meeting)")
            print("  schedule - Run continuously with scheduled checks")
            print("  test     - Test configuration and API connections")
            print()
            print("🎯 Enhanced Features:")
            print("  • Teams Desktop App Integration")
            print("  • Automatic Audio Recording")
            print("  • AI-Generated Lecture Notes")
            print("  • Automatic Email Delivery")
            print()
            print("💡 If you're getting 'already processed' errors, use 'force' mode!")
            return 1
    else:
        # Default: run once
        logger.info("🚀 Running single enhanced class session (default mode)...")
        success = agent.run_single_check()
        return 0 if success else 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)