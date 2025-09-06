# app/main.py
"""
Auto-deployment system main entry point
"""
import sys
from .driver import InteractiveDriver
from .logging_system import init_logging, close_logging, LoggingContext


def main():
    """Main function"""
    try:
        # Initialize logging system
        with LoggingContext("logs") as logger:
            print(f"🚀 Starting deployment session: {logger.session_id}")
            print(f"📝 Logs will be saved to: {logger.session_log_file}")
            
            # Run deployment workflow
            driver = InteractiveDriver()
            result = driver.run()
            
            print(f"\n✅ Deployment session completed: {logger.session_id}")
            return result
            
    except KeyboardInterrupt:
        print("\n⚠️ Deployment interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Deployment failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()