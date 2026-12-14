"""The source box names the community just identified, never the one before.

Identifying a community URL after another one left the box naming the first
community: a community's address carries a uuid, not a name, so the box fell
back to the name kept from the previous identification. The component list
below it was redrawn for the new community, so the two disagreed. The same
kept name is what the run's archive is named after.
"""

from __future__ import annotations

import time

import pytest

from connections_export.fakeserver.model import (
    DEMO_CHILD_COMMUNITY_TITLE,
    DEMO_CHILD_COMMUNITY_UUID,
    DEMO_COMMUNITY_TITLE,
    DEMO_COMMUNITY_UUID,
)
from connections_export.pdf.browser import CHROMIUM_AVAILABLE, launch_browser

from .test_paste_does_not_duplicate import console_url  # noqa: F401 -- the fixture

pytestmark = pytest.mark.skipif(not CHROMIUM_AVAILABLE, reason="needs Chromium")

BASE = "https://demo.connections.example/communities/service/html/communitystart?communityUuid="

IDENTIFY = """(url) => {
  const field = document.getElementById('setup-url-input');
  field.value = url;
  document.getElementById('identify-url').click();
}"""


def _name(page) -> str:
    return page.eval_on_selector("#is-name", "el => el.textContent")


def _target_label(page) -> str | None:
    return page.evaluate(
        """() => new Promise((resolve) => {
          const original = window.fetch;
          window.fetch = (url, init) => {
            if (String(url).includes('/api/start')) {
              window.fetch = original;
              resolve(JSON.parse(init.body).target_label);
              return new Promise(() => {});
            }
            return original(url, init);
          };
          document.getElementById('start-ingest').click();
          setTimeout(() => resolve('(no start request)'), 5000);
        })"""
    )


def test_a_second_community_is_named_in_the_box_and_the_run(console_url):  # noqa: F811
    from playwright.sync_api import sync_playwright

    with sync_playwright() as play:
        browser = launch_browser(play)
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        # A deployment that takes its time: the box is read while the second
        # community's components are still being looked up.
        def slow(route):
            time.sleep(1.5)
            route.continue_()

        page.goto(console_url, wait_until="load")
        page.wait_for_timeout(800)
        page.click("#ov-demo")
        page.wait_for_timeout(600)

        page.evaluate(IDENTIFY, BASE + DEMO_COMMUNITY_UUID)
        page.wait_for_selector("#community-component-options .component-option", timeout=15000)
        page.wait_for_timeout(500)
        first = _name(page)

        page.route("**/api/community-components*", slow)
        page.click("#change-source")
        page.evaluate(IDENTIFY, BASE + DEMO_CHILD_COMMUNITY_UUID)
        page.wait_for_timeout(300)
        while_looking = _name(page)

        page.wait_for_selector("#community-component-options .component-option", timeout=15000)
        page.wait_for_timeout(500)
        after = _name(page)
        label = _target_label(page)
        browser.close()

    assert first == DEMO_COMMUNITY_TITLE, f"the box named the first community {first!r}"
    assert while_looking != DEMO_COMMUNITY_TITLE, "the box still names the previous community"
    assert after == DEMO_CHILD_COMMUNITY_TITLE, f"the box names {after!r}"
    assert label == DEMO_CHILD_COMMUNITY_TITLE
    assert errors == []
