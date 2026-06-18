def format_user_data(users):
    """Format user data for display"""
    formatted_users = []
    
    for user in users:
        # BUG: Assumes all users are dictionaries!
        formatted = f"Name: {user['name'].title()}, Age: {user['age']}"
        formatted_users.append(formatted)
    
    return formatted_users

def main():
    user_data = [
        {"name": "john doe", "age": 25},
        {"name": "jane smith", "age": 30},
        "invalid_user_data",  # This will cause TypeError!
        {"name": "bob wilson", "age": 35}
    ]
    
    print("Formatting user data...")
    try:
        formatted = format_user_data(user_data)
        for user in formatted:
            print(user)
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()