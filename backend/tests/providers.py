"""Install fail-closed SDK doubles before importing any endpoint modules."""
import os
from types import SimpleNamespace
from unittest.mock import patch

import pytest


def configure_test_app(stack, targets):
    stack.enter_context(patch.dict(os.environ, {
        "APP_ENV": "test",
        "DATABASE_URL": "postgresql://disabled@disabled.invalid/disabled",
        "REDIS_URL": targets.redis if targets else "redis://disabled.invalid:6379",
        "SECRET_KEY": "isolated-test-signing-key-never-for-use-outside-tests",
        "FRONTEND_URL": "https://frontend.example.invalid",
        "GOOGLE_REDIRECT_URI": "http://test/api/v1/auth/google/callback",
        "PROXY_SHARED_SECRET": "",
        "GOOGLE_CLIENT_ID": "dummy", "GOOGLE_CLIENT_SECRET": "dummy",
        "GOOGLE_API_KEY": "dummy", "RAZORPAY_KEY_ID": "dummy",
        "RAZORPAY_KEY_SECRET": "dummy", "RESEND_API_KEY": "dummy",
        "RAZORPAY_WEBHOOK_SECRET": "dummy",
        "EMAIL_FROM": "test@example.invalid",
        "ALGORITHM": "HS256", "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
    }))
    stack.enter_context(patch("pydantic_settings.DotEnvSettingsSource._read_env_files", return_value={}))
    block_providers(stack)


def unexpected(*args, **kwargs):
    # pytest.fail escapes provider error handlers that catch Exception.
    pytest.fail("Unexpected provider call: explicitly mock the expected operation")


def block_providers(stack):
    gemini = SimpleNamespace(models=SimpleNamespace(
        generate_content=unexpected, embed_content=unexpected,
    ))
    razorpay = SimpleNamespace(
        order=SimpleNamespace(create=unexpected, payments=unexpected),
        payment=SimpleNamespace(refund=unexpected, fetch=unexpected, fetch_multiple_refund=unexpected),
        utility=SimpleNamespace(verify_payment_signature=unexpected, verify_webhook_signature=unexpected),
    )
    oauth = SimpleNamespace(
        register=lambda **kwargs: None,
        google=SimpleNamespace(
            authorize_redirect=unexpected, authorize_access_token=unexpected,
        ),
    )
    stack.enter_context(patch("google.genai.Client", return_value=gemini))
    stack.enter_context(patch("razorpay.Client", return_value=razorpay))
    stack.enter_context(patch("resend.Emails.send", new=unexpected))
    stack.enter_context(patch("authlib.integrations.starlette_client.OAuth", return_value=oauth))
