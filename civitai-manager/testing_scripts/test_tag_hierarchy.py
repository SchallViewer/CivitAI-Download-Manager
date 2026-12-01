#!/usr/bin/env python3
"""
Quick test for the tag hierarchy fix script
"""
import sys
import os

# Add the civitai-manager to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'civitai-manager'))

def test_tag_hierarchy_logic():
    """Test the tag hierarchy logic"""
    print("Testing Tag Hierarchy Logic")
    print("=" * 40)
    
    # Test data
    test_cases = [
        {
            'name': 'Model with meme tag (should pick meme)',
            'tags': [{'name': 'toys'}, {'name': 'meme'}, {'name': 'character'}],
            'expected': 'meme'
        },
        {
            'name': 'Model with character tag only',
            'tags': [{'name': 'toys'}, {'name': 'character'}, {'name': 'vehicles'}],
            'expected': 'character'
        },
        {
            'name': 'Model with no hierarchy tags (should pick first)',
            'tags': [{'name': 'toys'}, {'name': 'vehicles'}, {'name': 'buildings'}],
            'expected': 'toys'
        },
        {
            'name': 'Model with multiple hierarchy tags (should pick highest priority)',
            'tags': [{'name': 'style'}, {'name': 'meme'}, {'name': 'concept'}],
            'expected': 'meme'
        }
    ]
    
    # Default hierarchy
    priority = ['meme','concept','character','style','clothing','pose']
    
    for test in test_cases:
        print(f"\nTest: {test['name']}")
        print(f"Tags: {[t['name'] for t in test['tags']]}")
        
        # Extract tag names
        names = [t['name'] for t in test['tags']]
        
        # Apply hierarchy logic
        lower_map = {n.lower(): n for n in names}
        chosen = None
        for p in priority:
            if p in lower_map:
                chosen = lower_map[p]
                break
        if not chosen and names:
            chosen = names[0]
            
        print(f"Expected: {test['expected']}")
        print(f"Got: {chosen}")
        
        if chosen == test['expected']:
            print("✓ PASS")
        else:
            print("✗ FAIL")

if __name__ == "__main__":
    test_tag_hierarchy_logic()
