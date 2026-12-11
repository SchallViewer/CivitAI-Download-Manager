#!/usr/bin/env python3
"""
Test script for model recovery functionality
"""
import sys
import os
import tempfile
import shutil

# Add the civitai-manager to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'civitai-manager'))

from database import DatabaseManager
from model_recovery import ModelRecoveryManager
from settings import SettingsManager
from PyQt5.QtWidgets import QApplication

def test_recovery_savepoint():
    """Test the transaction functionality"""
    print("Testing Model Recovery Transaction Functionality")
    print("=" * 60)
    
    # Create temporary database
    temp_db = tempfile.mktemp(suffix=".db")
    db_manager = DatabaseManager(temp_db)
    
    try:
        # Test transaction start
        print("1. Testing transaction start...")
        success = db_manager.begin_transaction()
        if success:
            print("   ✓ Transaction started successfully")
        else:
            print("   ✗ Failed to start transaction")
            return False
        
        # Add some test data
        print("2. Adding test data...")
        test_model_data = {
            'id': 999999,
            'name': 'Test Model',
            'type': 'LORA',
            'tags': [{'name': 'test'}],
            'creator': {'username': 'test_user'},
            'description': 'Test description'
        }
        
        test_version_data = {
            'id': 888888,
            'modelId': 999999,
            'name': 'Test Version',
            'baseModel': 'SD 1.5',
            'trainedWords': ['test', 'keyword']
        }
        
        db_manager.store_model(test_model_data, auto_commit=False)
        db_manager.store_version(test_version_data, auto_commit=False)
        print("   ✓ Test data added")
        
        # Verify data exists
        print("3. Verifying data exists...")
        with db_manager._lock:
            cursor = db_manager.conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM models WHERE model_id = 999999")
            model_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM versions WHERE version_id = 888888")
            version_count = cursor.fetchone()[0]
        
        if model_count == 1 and version_count == 1:
            print("   ✓ Data verified in database")
        else:
            print("   ✗ Data verification failed")
            return False
        
        # Test rollback
        print("4. Testing rollback...")
        success = db_manager.rollback_transaction()
        if success:
            print("   ✓ Rollback executed")
        else:
            print("   ✗ Rollback failed")
            return False
        
        # Verify data is gone
        print("5. Verifying rollback...")
        with db_manager._lock:
            cursor = db_manager.conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM models WHERE model_id = 999999")
            model_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM versions WHERE version_id = 888888")
            version_count = cursor.fetchone()[0]
        
        if model_count == 0 and version_count == 0:
            print("   ✓ Rollback successful - data removed")
            return True
        else:
            print("   ✗ Rollback failed - data still exists")
            return False
            
    except Exception as e:
        print(f"   ✗ Error during test: {e}")
        return False
    finally:
        # Cleanup
        try:
            if os.path.exists(temp_db):
                os.remove(temp_db)
        except Exception:
            pass

def test_hash_calculation():
    """Test SHA256 hash calculation"""
    print("\nTesting SHA256 Hash Calculation")
    print("=" * 40)
    
    # Create a test file
    test_content = b"This is a test model file content for hash calculation"
    temp_file = tempfile.mktemp(suffix=".safetensors")
    
    try:
        with open(temp_file, 'wb') as f:
            f.write(test_content)
        
        # Calculate hash using recovery worker method
        from model_recovery import RecoveryWorker
        worker = RecoveryWorker("", None, "")
        
        file_hash = worker.calculate_sha256(temp_file)
        expected_hash = "A7F098C0A2C4B5F2E8D9F1A6B3C7E4D2F8A1B9C6E5D8F2A7B4C1E9F6D3A8B5C2"  # Example
        
        print(f"File hash: {file_hash}")
        
        if file_hash and len(file_hash) == 64:
            print("   ✓ Hash calculation successful")
            return True
        else:
            print("   ✗ Hash calculation failed")
            return False
            
    except Exception as e:
        print(f"   ✗ Error during hash test: {e}")
        return False
    finally:
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except Exception:
            pass

def main():
    """Run all tests"""
    print("Model Recovery System Tests")
    print("=" * 80)
    
    tests_passed = 0
    total_tests = 2
    
    # Test savepoint functionality
    if test_recovery_savepoint():
        tests_passed += 1
    
    # Test hash calculation
    if test_hash_calculation():
        tests_passed += 1

    print("\n" + "=" * 80)
    print(f"Test Results: {tests_passed}/{total_tests} tests passed")
    
    if tests_passed == total_tests:
        print("✓ All tests passed! Recovery system is ready for use.")
        return True
    else:
        print("✗ Some tests failed. Please check the implementation.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
