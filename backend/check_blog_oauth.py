"""Offline browser round-trip using a mocked identity provider and temporary DB."""
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import check_blog_admin as smoke
from blog_auth.services import oauth


def exercise(page, origin, password):
    page.set_viewport_size({"width":375, "height":760})
    def authorize(route):
        url = urlsplit(route.request.url)
        provider = "github" if url.hostname == "github.com" else "google"
        state = parse_qs(url.query)["state"][0]
        callback = origin + "/api/auth/" + provider + "-callback?state=" + state + "&code=mock"
        route.fulfill(status=200, content_type="text/html",
                      body=f'<a href="{callback}">Allow</a>')
    page.route("https://github.com/login/oauth/**", authorize)
    page.route("https://accounts.google.com/**", authorize)
    page.goto(origin + "/account")
    page.get_by_text("GitHub 登录").click()
    page.get_by_text("Allow").click()
    smoke.expect(page.locator("#providers")).to_contain_text("已绑定 GitHub")
    page.locator("#edit-name").click()
    page.locator("#new-name").fill("星空_123")
    page.get_by_text("保存用户名").click()
    smoke.expect(page.locator("h1")).to_contain_text("星空_123")
    page.once("dialog", lambda d: d.accept())
    page.get_by_text("绑定 Google").click()
    page.get_by_text("Allow").click()
    smoke.expect(page.locator("#providers")).to_contain_text("已绑定 Google")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    profile = page.locator("#profile").inner_text()
    page.route(origin + "/", lambda route: route.fulfill(status=200, body="Blog"))
    page.get_by_role("link", name="进入博客").click()
    smoke.expect(page).to_have_url(origin + "/")
    page.goto(origin + "/account")
    smoke.expect(page.locator("#profile")).to_have_text(profile)
    page.locator("#logout").click()
    smoke.expect(page.locator("#enter-blog")).to_be_hidden()
    smoke.expect(page.locator("#logout")).to_be_hidden()
    page.get_by_text("Google 登录").click()
    page.get_by_text("Allow").click()
    smoke.expect(page.locator("#profile")).to_have_text(profile)
    smoke.expect(page.locator("h1")).to_contain_text("星空_123")
    print("Blog login, binding and return via second provider OK")


if __name__ == "__main__":
    smoke.exercise = exercise
    with patch.dict("os.environ", {p+"_CLIENT_"+k:"mock" for p in ("GITHUB","GOOGLE")
                                   for k in ("ID","SECRET")}), patch.object(
            oauth, "exchange", return_value=("123","player@example.com")):
        smoke.main()
