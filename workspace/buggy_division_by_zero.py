def calculate_average(numbers):
    """Calculate average of a list of numbers"""
    if not numbers:
        return 0  # Handle empty list case
    total = sum(numbers)
    return total / len(numbers)

def main():
    test_cases = [
        [1, 2, 3, 4, 5],
        [10, 20, 30],
        [],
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