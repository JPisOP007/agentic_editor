#!/usr/bin/env python3
"""
Demo script to test the Agentic Code Editor
"""

from agentic_editor import SimpleAgenticEditor, create_test_bug_file
import os

def main():
    print("🎯 Agentic Code Editor Demo")
    print("=" * 50)
    
    # Get API key (allow env fallback)
    env_present = bool(os.environ.get("GROQ_API_KEY"))
    api_key_input = input("Enter your Groq API key (leave blank to use env): ").strip()
    api_key = api_key_input or os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("❌ No Groq API key provided and GROQ_API_KEY not set in environment/.env")
        return
    
    # Create editor
    try:
        editor = SimpleAgenticEditor(api_key)
    except Exception as e:
        print(f"❌ Failed to initialize editor: {e}")
        return
    
    # Show available bug types
    bug_types = ["division_by_zero", "index_error", "type_error"]
    
    print("\n🐛 Available bug types:")
    for i, bug_type in enumerate(bug_types, 1):
        print(f"  {i}. {bug_type}")
    
    # Let user choose
    try:
        choice = int(input(f"\nChoose a bug type (1-{len(bug_types)}): ")) - 1
        if choice < 0 or choice >= len(bug_types):
            raise ValueError("Invalid choice")
        
        selected_bug = bug_types[choice]
    except (ValueError, IndexError):
        print("❌ Invalid choice, using 'division_by_zero'")
        selected_bug = "division_by_zero"
    
    # Create the buggy file
    print(f"\n📝 Creating {selected_bug} bug...")
    bug_file = create_test_bug_file(editor.workspace, selected_bug)
    print(f"✅ Created: {bug_file}")
    
    # Let the agent solve it
    problem = f"""
    I have a Python file called '{bug_file.name}' with a bug that causes it to crash or behave incorrectly.
    
    Please:
    1. Examine the code to understand what it's supposed to do
    2. Run it to see the actual error
    3. Identify and fix the bug
    4. Test your fix to make sure it works
    5. Explain what the bug was and how you fixed it
    """
    
    print(f"\n🚀 Starting debugging session...")
    success = editor.solve_problem(problem)
    
    if success:
        print(f"\n🎉 Debugging completed successfully!")
    else:
        print(f"\n⚠️  Debugging session ended (may need more iterations)")

if __name__ == "__main__":
    main()