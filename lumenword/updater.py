"""GitHub Releases semantic-version update checker for LumenWord."""

from __future__ import annotations

import re

import httpx

from lumenword.config import APP_VERSION


def parse_semver(tag: str) -> tuple[int, ...]:
    """Parse version strings like 'v1.2.0' or '1.3.1-beta' into comparable integer tuples."""
    cleaned = (tag or "").strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", cleaned)[:4]]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def check_github_release(
    repo: str,
    current_version: str = APP_VERSION,
    ui_lang: str = "zh",
) -> tuple[str, str, str, str]:
    """Query GitHub Releases API for the latest release.

    Returns:
        (status, latest_tag, release_url, message)
        status in {"update_available", "up_to_date", "error"}
    """
    clean_repo = (repo or "").strip().strip("/")
    clean_repo = re.sub(r"^https?://github\.com/", "", clean_repo, flags=re.IGNORECASE).strip("/")
    if not clean_repo or clean_repo.count("/") != 1:
        msg = (
            "Please enter a GitHub repo as owner/repo (e.g. yourname/LumenWord)"
            if ui_lang == "en"
            else "请填写正确的 GitHub 仓库名，格式为 用户名/LumenWord"
        )
        return "error", "", "", msg

    api_url = f"https://api.github.com/repos/{clean_repo}/releases/latest"
    try:
        with httpx.Client(
            timeout=8.0,
            follow_redirects=True,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"LumenWord/{current_version}",
            },
        ) as client:
            r = client.get(api_url)
            if r.status_code == 404:
                msg = (
                    f"No published releases found for {clean_repo}"
                    if ui_lang == "en"
                    else f"仓库 {clean_repo} 尚未发布任何 Release 版本"
                )
                return "error", "", "", msg
            r.raise_for_status()
            data = r.json()
    except Exception as exc:
        msg = (
            f"Update check failed: {exc}"
            if ui_lang == "en"
            else f"检查更新失败：{exc}"
        )
        return "error", "", "", msg

    tag = str(data.get("tag_name") or "").strip()
    html_url = str(data.get("html_url") or f"https://github.com/{clean_repo}/releases").strip()
    if not tag:
        msg = "Release tag missing" if ui_lang == "en" else "未解析到版本号"
        return "error", "", html_url, msg

    if parse_semver(tag) > parse_semver(current_version):
        msg = (
            f"New version {tag} available (current v{current_version})"
            if ui_lang == "en"
            else f"发现新版本 {tag}（当前 v{current_version}）"
        )
        return "update_available", tag, html_url, msg

    msg = (
        f"You are up to date (v{current_version})"
        if ui_lang == "en"
        else f"已是最新版本（v{current_version}）"
    )
    return "up_to_date", tag, html_url, msg
