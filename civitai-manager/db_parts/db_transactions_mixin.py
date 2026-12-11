import threading


class DatabaseTransactionsMixin:
    def begin_transaction(self):
        """Begin a database transaction"""
        self._lock.acquire()
        try:
            self.conn.execute('BEGIN IMMEDIATE')
            self._transaction_owner = threading.get_ident()
            return True
        except Exception as e:
            self._lock.release()
            print(f"Error beginning transaction: {e}")
            return False

    def commit_transaction(self):
        """Commit the current transaction"""
        try:
            with self._lock:
                self.conn.commit()
                return True
        except Exception as e:
            print(f"Error committing transaction: {e}")
            return False
        finally:
            if self._transaction_owner == threading.get_ident():
                self._transaction_owner = None
                self._lock.release()

    def rollback_transaction(self):
        """Rollback the current transaction"""
        try:
            with self._lock:
                if not self.conn.in_transaction:
                    return False
                self.conn.rollback()
                return True
        except Exception as e:
            print(f"Error rolling back transaction: {e}")
            return False
        finally:
            if self._transaction_owner == threading.get_ident():
                self._transaction_owner = None
                self._lock.release()
