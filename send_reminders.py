
#!/usr/bin/env python
"""
Script to run the event reminder service
"""
from main import app, scheduled_reminders

if __name__ == "__main__":
    with app.app_context():
        result = scheduled_reminders()
        print("Reminder service completed.")
