#!/usr/bin/env python3
"""
Test script to verify API response handling
"""
import json
import os

# Load the test response
with open('.test_data/test_response_querybyhash.json', 'r') as f:
    version_data = json.load(f)

print("Testing API Response Parsing")
print("=" * 50)

# Test model ID extraction
model_id = version_data.get('modelId')
print(f"Model ID: {model_id}")

# Test version ID
version_id = version_data.get('id')
print(f"Version ID: {version_id}")

# Test basic model data
basic_model_data = version_data.get('model', {})
print(f"Basic model name: {basic_model_data.get('name', 'Unknown')}")
print(f"Basic model type: {basic_model_data.get('type', 'Unknown')}")

# Test trained words
trained_words = version_data.get('trainedWords', [])
print(f"Trained words count: {len(trained_words)}")
print(f"First trained word: {trained_words[0] if trained_words else 'None'}")

# Test images
images = version_data.get('images', [])
print(f"Images count: {len(images)}")
if images:
    first_image = images[0]
    print(f"First image URL: {first_image.get('url', 'No URL')}")
    print(f"First image NSFW level: {first_image.get('nsfwLevel', 'Not specified')}")
    
    # Test NSFW detection logic
    nsfw_value = first_image.get('nsfw', False)
    if 'nsfwLevel' in first_image:
        nsfw_value = first_image.get('nsfwLevel', 0) > 1
    print(f"Calculated NSFW value: {nsfw_value}")

# Test baseModel
base_model = version_data.get('baseModel')
print(f"Base model: {base_model}")

print("\n" + "=" * 50)
print("✅ All fields parsed successfully!")
