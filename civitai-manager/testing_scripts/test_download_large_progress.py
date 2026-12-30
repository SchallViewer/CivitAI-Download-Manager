from download_manager import DownloadTask


def test_progress_signal_preserves_byte_counts_above_two_gibibytes(tmp_path):
    task = DownloadTask(
        "weights.safetensors", "https://example.test/weights",
        str(tmp_path / "weights.safetensors"),
    )
    received = []
    task.signals.progress.connect(lambda *args: received.append(args))

    task.signals.progress.emit(task.file_name, 2**31, 3 * 2**30)

    assert received == [(task.file_name, 2**31, 3 * 2**30)]
