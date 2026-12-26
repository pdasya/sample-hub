import re

from sample_hub_api.shared.email.content import Button, Code, Email

EMAIL = Email(
    to="person@example.com",
    subject="Invented subject",
    heading="Invented heading",
    body=(
        "First paragraph.",
        Code("Your code", "482913"),
        Button("Open it", "https://hub.example.com/a?b=1&c=2"),
    ),
)


def test_text_has_everything() -> None:
    assert EMAIL.as_text() == (
        "First paragraph.\n\nYour code: 482913\n\nOpen it:\nhttps://hub.example.com/a?b=1&c=2\n"
    )


def test_page_has_everything_and_loads_nothing() -> None:
    page = EMAIL.as_html()

    for part in ("Invented heading", "First paragraph.", ">482913<", ">Open it</a>"):
        assert part in page
    assert 'href="https://hub.example.com/a?b=1&amp;c=2"' in page
    assert re.findall(r'src="(\w+):', page) == ["cid"]
    assert "url(" not in page


def test_chosen_text_cannot_add_markup() -> None:
    chosen = "<b>\"&'"
    email = Email(
        to="person@example.com",
        subject=chosen,
        heading=chosen,
        body=(chosen, Code(chosen, chosen), Button(chosen, chosen)),
    )

    page = email.as_html()

    assert "<b>" not in page
    assert page.count('href="&lt;b&gt;&quot;&amp;&#x27;"') == 2
