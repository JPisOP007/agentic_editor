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