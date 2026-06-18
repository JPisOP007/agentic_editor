import json
import subprocess
import sys
from pathlib import Path
import re
import os
from typing import Optional, List
try:
    from groq import Groq  # type: ignore
except ImportError:
    Groq = None  # type: ignore

try:
    from dotenv import load_dotenv  # type: ignore
except ImportError:
    load_dotenv = lambda *a, **k: None  # type: ignore

class SimpleAgenticEditor:
    def __init__(self, api_key: Optional[str] = None):
        """Simpler agentic editor using Groq API."""
        load_dotenv()
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("Groq API key missing. Set GROQ_API_KEY in .env or pass api_key.")
        if Groq is None:
            raise ImportError("groq package not installed. Add to requirements.txt.")

        self._client = Groq(api_key=self.api_key)
        self.model_name = self._select_model()

        self.workspace = Path("./workspace")
        self.workspace.mkdir(exist_ok=True)
        print(f"✅ Workspace created at: {self.workspace.absolute()}")
        
    def read_file(self, file_path: str) -> str:
        """Read a file from the workspace"""
        try:
            full_path = self.workspace / file_path
            if not full_path.exists():
                return f"❌ File {file_path} does not exist"
            
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return f"📄 Content of {file_path}:\n```python\n{content}\n```"
        except Exception as e:
            return f"❌ Error reading {file_path}: {e}"
    
    def write_file(self, file_path: str, content: str) -> str:
        """Write content to a file in the workspace"""
        try:
            full_path = self.workspace / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"✅ Successfully wrote to {file_path}"
        except Exception as e:
            return f"❌ Error writing {file_path}: {e}"
    
    def list_files(self) -> str:
        """List all files in the workspace"""
        try:
            files = []
            for item in self.workspace.rglob('*'):
                if item.is_file():
                    rel_path = item.relative_to(self.workspace)
                    files.append(f"📄 {rel_path}")
            
            if not files:
                return "📁 Workspace is empty"
            
            return "📁 Files in workspace:\n" + "\n".join(files)
        except Exception as e:
            return f"❌ Error listing files: {e}"
    
    def run_code(self, file_path: str) -> str:
        """Execute a Python file and return the output"""
        try:
            full_path = self.workspace / file_path
            if not full_path.exists():
                return f"❌ File {file_path} does not exist"
            
            print(f"🏃 Running {file_path}...")
            
            result = subprocess.run(
                [sys.executable, str(full_path)],
                cwd=self.workspace,
                capture_output=True, 
                text=True, 
                timeout=30
            )
            
            output = f"🔧 Execution Results for {file_path}:\n"
            output += f"Exit code: {result.returncode}\n"
            
            if result.stdout:
                output += f"\n📤 STDOUT:\n{result.stdout}"
            if result.stderr:
                output += f"\n🚨 STDERR:\n{result.stderr}"
            
            return output
        except subprocess.TimeoutExpired:
            return "⏰ Code execution timed out (30 seconds)"
        except Exception as e:
            return f"❌ Error running {file_path}: {e}"
    
    def parse_and_execute_tools(self, response_text: str) -> list:
        """Parse the AI response for tool calls and execute them"""
        results = []
        
        # Look for tool calls in various formats
        patterns = [
            # Standard format: TOOL: function()
            (r'TOOL:\s*list_files\(\)', lambda: self.list_files()),
            (r'TOOL:\s*read_file\([\'"]([^\'"]+)[\'"]\)', lambda m: self.read_file(m.group(1))),
            (r'TOOL:\s*run_code\([\'"]([^\'"]+)[\'"]\)', lambda m: self.run_code(m.group(1))),
            
            # Code block format: ```tool_code function() ```
            (r'```tool_code\s*list_files\(\)', lambda: self.list_files()),
            (r'```tool_code\s*read_file\([\'"]([^\'"]+)[\'"]\)', lambda m: self.read_file(m.group(1))),
            (r'```tool_code\s*run_code\([\'"]([^\'"]+)[\'"]\)', lambda m: self.run_code(m.group(1))),
            
            # Simple mentions in text
            (r'\blist_files\(\)', lambda: self.list_files()),
            (r'\bread_file\([\'"]([^\'"]+)[\'"]\)', lambda m: self.read_file(m.group(1))),
            (r'\brun_code\([\'"]([^\'"]+)[\'"]\)', lambda m: self.run_code(m.group(1))),
        ]
        
        for pattern, func in patterns:
            matches = list(re.finditer(pattern, response_text))
            for match in matches:
                try:
                    if match.groups():  # Has capture groups (filename)
                        result = func(match)
                        tool_name = pattern.split('\\')[0].split('*')[1] if '*' in pattern else 'tool'
                        results.append((tool_name, match.group(0), result))
                    else:  # No capture groups
                        result = func()
                        results.append(('list_files', 'list_files()', result))
                except Exception as e:
                    results.append(('error', match.group(0), f"❌ Error: {e}"))
        
        # Handle write_file with multiline content
        write_patterns = [
            r'TOOL:\s*write_file\([\'"]([^\'"]+)[\'"],\s*[\'\"]{3}(.*?)[\'\"]{3}\)',
            r'write_file\([\'"]([^\'"]+)[\'"],\s*[\'\"]{3}(.*?)[\'\"]{3}\)'
        ]
        
        for pattern in write_patterns:
            matches = re.findall(pattern, response_text, re.DOTALL)
            for file_path, content in matches:
                result = self.write_file(file_path, content.strip())
                results.append(('write_file', f'write_file("{file_path}", ...)', result))
        
        return results
    
    def solve_problem(self, problem_description: str, max_iterations: int = 10):
        """Main problem-solving method"""
        print(f"🚀 Starting problem-solving session...")
        print(f"📝 Problem: {problem_description}\n")
        
        system_prompt = """You are an expert Python debugging assistant with access to these tools:

AVAILABLE TOOLS:
- TOOL: list_files() → List all files in the workspace
- TOOL: read_file("filename.py") → Read a specific file  
- TOOL: run_code("filename.py") → Execute a Python file
- TOOL: write_file("filename.py", '''content''') → Write/update a file

CRITICAL INSTRUCTIONS:
1. Use the EXACT format: TOOL: function_name()
2. Use ONE tool per response - wait for results
3. When you believe the problem is completely solved, end with: "PROBLEM SOLVED: [explanation]"

DEBUGGING WORKFLOW:
1. List files → 2. Read buggy file → 3. Run to see error → 4. Write fix → 5. Test fix → 6. Declare "PROBLEM SOLVED"

Start by listing files to see what's available."""

        conversation_context = f"{system_prompt}\n\nProblem: {problem_description}\n\nBegin:"
        
        for iteration in range(max_iterations):
            print(f"\n{'='*60}")
            print(f"🔄 ITERATION {iteration + 1}")
            print(f"{'='*60}")
            
            try:
                # Get AI response
                completion = self._client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": "You are a Python debugging AI. Use tools precisely."},
                        {"role": "user", "content": conversation_context}
                    ],
                    temperature=0.2,
                    max_tokens=800
                )
                response_text = completion.choices[0].message.content or ""
                
                print(f"\n🤖 AI Agent says:")
                print("-" * 40)
                print(response_text)
                
                # Check if problem is solved
                if "PROBLEM SOLVED:" in response_text:
                    print(f"\n🎉 SUCCESS! Agent has solved the problem!")
                    explanation = response_text.split("PROBLEM SOLVED:")[1].strip()
                    print(f"📋 Explanation: {explanation}")
                    return True
                
                # Execute any tool calls
                tool_results = self.parse_and_execute_tools(response_text)
                
                if tool_results:
                    print(f"\n🔧 Executing {len(tool_results)} tool(s):")
                    print("-" * 40)
                    
                    # Show and execute each tool
                    for tool_name, call, result in tool_results:
                        print(f"\n▶️  {call}")
                        print(result)
                    
                    # Add results to conversation context
                    conversation_context += f"\n\nYou: {response_text}\n"
                    for tool_name, call, result in tool_results:
                        conversation_context += f"\nTool Result: {result}\n"
                    
                    conversation_context += "\nContinue with next step (use ONE tool at a time):"
                    
                else:
                    # No tools used - prompt to continue or finish
                    if any(phrase in response_text.lower() for phrase in 
                          ["complete", "fixed", "working", "done", "solved"]):
                        # Agent thinks it's done but didn't use the PROBLEM SOLVED format
                        conversation_context += f"\n\nYou: {response_text}\nIf the problem is truly solved, respond with 'PROBLEM SOLVED: [your explanation]'. Otherwise, continue debugging."
                    else:
                        # Agent seems to need guidance
                        conversation_context += f"\n\nYou: {response_text}\nWhat's the next step? Use ONE tool."
                
            except Exception as e:
                print(f"❌ Error in iteration {iteration + 1}: {e}")
                import traceback
                print(f"Full error: {traceback.format_exc()}")
                break
        
        print(f"\n⚠️  Reached maximum iterations ({max_iterations}) - Agent may need more time")
        return False

    # -----------------
    # Model selection
    # -----------------
    def _select_model(self) -> str:
        preferred = [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "deepseek-r1-distill-llama-70b",
        ]
        errors: List[str] = []
        # Try listing
        available: List[str] = []
        try:
            listing = self._client.models.list()
            if hasattr(listing, 'data'):
                for m in listing.data:  # type: ignore
                    mid = getattr(m, 'id', None)
                    if mid:
                        available.append(mid)
        except Exception as e:
            errors.append(f"list failed: {e}")
        for m in preferred:
            if m in available:
                print(f"✅ Using Groq model (listed): {m}")
                return m
        for m in preferred:
            try:
                _ = self._client.chat.completions.create(
                    model=m,
                    messages=[{"role": "system", "content": "probe"}, {"role": "user", "content": "ping"}],
                    max_tokens=1,
                    temperature=0
                )
                print(f"✅ Using Groq model (probed): {m}")
                return m
            except Exception as e:
                errors.append(f"probe {m} failed: {e}")
        raise RuntimeError(f"No Groq model available. Tried {preferred}. Errors: {'; '.join(errors[-4:])}")


def create_test_bug_file(workspace_path: Path, bug_type: str):
    """Create different types of buggy files for testing"""
    
    bugs = {
        "division_by_zero": '''
def calculate_average(numbers):
    """Calculate average of a list of numbers"""
    total = sum(numbers)
    return total / len(numbers)  # BUG: Division by zero if list is empty!

def main():
    test_cases = [
        [1, 2, 3, 4, 5],
        [10, 20, 30],
        [],  # This will cause the crash!
        [7, 14, 21]
    ]
    
    print("Testing average calculation...")
    for i, numbers in enumerate(test_cases, 1):
        try:
            avg = calculate_average(numbers)
            print(f"Test {i}: Average of {numbers} = {avg:.2f}")
        except Exception as e:
            print(f"Test {i}: ERROR - {e}")

if __name__ == "__main__":
    main()
''',
        
        "index_error": '''
def process_pairs(list1, list2):
    """Process pairs of items from two lists"""
    results = []
    
    print(f"Processing {len(list1)} items from list1 with {len(list2)} items from list2")
    
    for i in range(len(list1)):
        # BUG: Assumes both lists are the same length!
        combined = f"{list1[i]}-{list2[i]}"
        results.append(combined)
    
    return results

def main():
    names = ["Alice", "Bob", "Charlie", "David"]
    ages = [25, 30]  # Shorter list - will cause IndexError!
    
    print("Creating name-age pairs...")
    pairs = process_pairs(names, ages)
    
    for pair in pairs:
        print(pair)

if __name__ == "__main__":
    main()
''',
        
        "type_error": '''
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
'''
    }
    
    if bug_type in bugs:
        file_path = workspace_path / f"buggy_{bug_type}.py"
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(bugs[bug_type].strip())
        return file_path
    else:
        raise ValueError(f"Unknown bug type: {bug_type}")


# Demo runner
def create_demo_runner():
    """Create the run_demo.py file"""
    demo_code = '''#!/usr/bin/env python3
"""Demo script to test the Agentic Code Editor"""

from final_polished_agent import SimpleAgenticEditor, create_test_bug_file

def main():
    print("🎯 Agentic Code Editor Demo")
    print("=" * 50)
    
    # Get API key
    api_key = input("Enter your Gemini API key: ").strip()
    
    if not api_key:
        print("❌ No API key provided!")
        return
    
    # Create editor
    try:
        editor = SimpleAgenticEditor(api_key)
    except Exception as e:
        print(f"❌ Failed to initialize editor: {e}")
        return
    
    # Show available bug types
    bug_types = ["division_by_zero", "index_error", "type_error"]
    
    print("\\n🐛 Available bug types:")
    for i, bug_type in enumerate(bug_types, 1):
        print(f"  {i}. {bug_type}")
    
    # Let user choose
    try:
        choice = int(input(f"\\nChoose a bug type (1-{len(bug_types)}): ")) - 1
        if choice < 0 or choice >= len(bug_types):
            raise ValueError("Invalid choice")
        
        selected_bug = bug_types[choice]
    except (ValueError, IndexError):
        print("❌ Invalid choice, using 'division_by_zero'")
        selected_bug = "division_by_zero"
    
    # Create the buggy file
    print(f"\\n📝 Creating {selected_bug} bug...")
    bug_file = create_test_bug_file(editor.workspace, selected_bug)
    print(f"✅ Created: {bug_file}")
    
    # Let the agent solve it
    problem = f"""I have a Python file called '{bug_file.name}' with a bug that causes it to crash or behave incorrectly.

Please:
1. Examine the code to understand what it's supposed to do
2. Run it to see the actual error
3. Identify and fix the bug
4. Test your fix to make sure it works
5. Explain what the bug was and how you fixed it"""
    
    print(f"\\n🚀 Starting debugging session...")
    success = editor.solve_problem(problem)
    
    if success:
        print(f"\\n🎉 Debugging completed successfully!")
    else:
        print(f"\\n⚠️  Debugging session ended (may need more iterations)")

if __name__ == "__main__":
    main()
'''
    
    with open("run_demo.py", 'w') as f:
        f.write(demo_code)
    print("✅ Created run_demo.py")


if __name__ == "__main__":
    print("🔧 Final Polished Agentic Code Editor")
    print("=" * 50)
    
    # You need to set your API key here
    API_KEY = "YOUR_GEMINI_API_KEY_HERE"  # Replace with your actual key
    
    if API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        print("❌ Please set your Gemini API key in the code!")
        print("Get one from: https://makersuite.google.com/app/apikey")
        exit(1)
    
    # Create the editor
    editor = SimpleAgenticEditor(API_KEY)
    
    # Create a test bug
    bug_file = create_test_bug_file(editor.workspace, "division_by_zero")
    print(f"📁 Created test file: {bug_file}")
    
    # Ask the agent to fix it
    problem = f"""I have a Python file called '{bug_file.name}' that has a bug causing it to crash.
Please analyze the code, find the bug, fix it, and verify that your fix works by running the corrected code."""
    
    success = editor.solve_problem(problem)
    
    if success:
        print("\n🎊 All done! The agent successfully solved the problem!")
    else:
        print("\n⚠️  Agent reached iteration limit - may need more time")