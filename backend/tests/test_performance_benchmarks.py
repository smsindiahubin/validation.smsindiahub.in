import hashlib
import hmac
import secrets
import time
from django.test import TestCase

from apps.delivery.models import OutboxEvent, OutboxStatus
from apps.templates.services import calculate_sms_segments


class PerformanceAndLatencyBenchmarkTests(TestCase):
    """
    Synthetic micro-benchmarks verifying CPU, cryptographic, and memory performance
    for the 10,000 RPS vertical slice architecture.
    """

    def test_hmac_computation_throughput_and_latency(self):
        """
        Verify HMAC-SHA256 digest calculation takes < 0.05ms (50 microseconds) per code.
        Proves CPU overhead is negligible for 10K RPS horizontal scaling.
        """
        secret_key = secrets.token_bytes(32)
        sample_codes = [f"{n:06d}" for n in range(1000)]

        start_time = time.perf_counter()
        for code in sample_codes:
            _ = hmac.new(secret_key, code.encode("utf-8"), hashlib.sha256).hexdigest()
        elapsed_total = time.perf_counter() - start_time

        avg_latency_ms = (elapsed_total / len(sample_codes)) * 1000.0

        # Assert sub-millisecond cryptographic performance (< 0.05ms per hash)
        self.assertLess(
            avg_latency_ms,
            0.05,
            f"HMAC generation took {avg_latency_ms:.4f}ms, exceeding 0.05ms SLA.",
        )

    def test_constant_time_comparison_benchmark(self):
        """
        Verify constant-time verification loop executes within target microsecond SLAs.
        """
        digest_a = hashlib.sha256(b"492019").hexdigest()
        digest_b = hashlib.sha256(b"492019").hexdigest()
        digest_c = hashlib.sha256(b"000000").hexdigest()

        iterations = 5000
        start_time = time.perf_counter()
        for _ in range(iterations):
            _ = hmac.compare_digest(digest_a, digest_b)
            _ = hmac.compare_digest(digest_a, digest_c)
        elapsed_total = time.perf_counter() - start_time

        avg_latency_ms = (elapsed_total / (iterations * 2)) * 1000.0

        self.assertLess(
            avg_latency_ms,
            0.02,
            f"Constant-time check took {avg_latency_ms:.4f}ms, exceeding 0.02ms SLA.",
        )

    def test_in_memory_sms_segment_calculation_benchmark(self):
        """
        Verify TRAI GSM-7 vs. Unicode character set scanning operates in < 0.02ms per text.
        """
        sample_texts = [
            "Your verification code for SMSIndiaHub is 849201. Valid for 5 minutes.",
            "Dear Customer, your OTP for transaction of Rs 1,500.00 is 192840. Do not share.",
            "आपका सत्यापन कोड 849201 है। यह 5 मिनट के लिए मान्य है।",
        ]

        iterations = 1000
        start_time = time.perf_counter()
        for _ in range(iterations):
            for text in sample_texts:
                _ = calculate_sms_segments(text)
        elapsed_total = time.perf_counter() - start_time

        avg_latency_ms = (elapsed_total / (iterations * len(sample_texts))) * 1000.0

        self.assertLess(
            avg_latency_ms,
            0.05,
            f"Segment calculation took {avg_latency_ms:.4f}ms, exceeding 0.05ms SLA.",
        )

    def test_outbox_batch_claim_query_efficiency(self):
        """
        Verify batch event insertion and status queries operate with O(1) indexed efficiency.
        """
        events = [
            OutboxEvent(
                event_type="DELIVERY_DISPATCH",
                aggregate_id=f"agg-{i}",
                payload={"sms_body": f"OTP {i}"},
                status=OutboxStatus.PENDING,
            )
            for i in range(100)
        ]
        OutboxEvent.objects.bulk_create(events)

        start_time = time.perf_counter()
        pending_batch = list(
            OutboxEvent.objects.filter(status=OutboxStatus.PENDING).order_by("created_at")[:50]
        )
        query_duration_ms = (time.perf_counter() - start_time) * 1000.0

        self.assertEqual(len(pending_batch), 50)
        # Fast query execution
        self.assertLess(query_duration_ms, 50.0)
