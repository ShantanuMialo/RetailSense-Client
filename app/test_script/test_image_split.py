"""
Test script to verify the split_base64_images function logic
"""

def split_base64_images(images_str):
    """
    Correctly split a string containing one or more base64-encoded images.
    Handles Data URI format: 'data:image/png;base64,DATA' or raw base64 strings.
    Multiple images can be separated by commas if they are Data URIs.
    
    Returns a list of base64 strings (without the data URI prefix).
    """
    if not images_str:
        return []
    
    # Check if the string contains Data URI scheme
    if images_str.startswith('data:'):
        # Split by 'data:' to find multiple Data URIs
        parts = images_str.split('data:')
        image_list = []
        
        for part in parts:
            if not part.strip():
                continue
            
            # Each part should be like "image/png;base64,ACTUALDATA" or "image/png;base64,ACTUALDATA,data:..."
            # Find the base64 data after the comma
            if ',' in part:
                # Split only on the first comma (separates metadata from data)
                prefix, data = part.split(',', 1)
                
                # The data might have trailing ",data:" if there's another image
                # We need to handle this by finding where the next image starts
                if ',data:' in data:
                    # Extract only the base64 part before the next data URI
                    data = data.split(',data:')[0]
                
                image_list.append(data.strip())
        
        return image_list
    else:
        # If no Data URI scheme, assume it's raw base64 (possibly comma-separated)
        # This is the old format - just split by comma
        return [img.strip() for img in images_str.split(',') if img.strip()]


# Test cases
print("=" * 60)
print("Testing split_base64_images function")
print("=" * 60)

# Test 1: Single Data URI
test1 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUA"
result1 = split_base64_images(test1)
print(f"\nTest 1: Single Data URI")
print(f"Input: {test1[:50]}...")
print(f"Output: {result1}")
print(f"Expected: 1 image")
print(f"✓ PASS" if len(result1) == 1 else "✗ FAIL")

# Test 2: Multiple Data URIs separated by comma
test2 = "data:image/png;base64,ABC123XYZ,data:image/png;base64,DEF456UVW"
result2 = split_base64_images(test2)
print(f"\nTest 2: Multiple Data URIs")
print(f"Input: {test2}")
print(f"Output: {result2}")
print(f"Expected: 2 images ['ABC123XYZ', 'DEF456UVW']")
print(f"✓ PASS" if len(result2) == 2 and result2[0] == 'ABC123XYZ' and result2[1] == 'DEF456UVW' else "✗ FAIL")

# Test 3: Raw base64 strings (old format)
test3 = "ABC123,DEF456,GHI789"
result3 = split_base64_images(test3)
print(f"\nTest 3: Raw base64 strings")
print(f"Input: {test3}")
print(f"Output: {result3}")
print(f"Expected: 3 images ['ABC123', 'DEF456', 'GHI789']")
print(f"✓ PASS" if len(result3) == 3 else "✗ FAIL")

# Test 4: Single raw base64
test4 = "iVBORw0KGgoAAAANSUhEUgAAAAUA"
result4 = split_base64_images(test4)
print(f"\nTest 4: Single raw base64")
print(f"Input: {test4}")
print(f"Output: {result4}")
print(f"Expected: 1 image")
print(f"✓ PASS" if len(result4) == 1 else "✗ FAIL")

# Test 5: Empty string
test5 = ""
result5 = split_base64_images(test5)
print(f"\nTest 5: Empty string")
print(f"Input: '{test5}'")
print(f"Output: {result5}")
print(f"Expected: 0 images")
print(f"✓ PASS" if len(result5) == 0 else "✗ FAIL")

print("\n" + "=" * 60)
print("All tests completed!")
print("=" * 60)
