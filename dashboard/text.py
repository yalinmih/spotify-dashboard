"""Small helpers for the sentences on the page."""


def hours(value: float) -> str:
    return f"{value:,.0f} {'hour' if round(value) == 1 else 'hours'}"


def span(first, last) -> str:
    """5 to 25 February 2024, or 15 July to 11 August 2024: nothing is said twice."""
    if first == last:
        return f"{last.day} {last:%B %Y}"
    start = f"{first.day}"
    if (first.year, first.month) != (last.year, last.month):
        start += f" {first:%B}"
    if first.year != last.year:
        start += f" {first.year}"
    return f"{start} to {last.day} {last:%B %Y}"


def markdown(text: str) -> str:
    """Artist names can contain characters that mean something in Markdown."""
    return "".join(f"\\{char}" if char in r"\`*_{}[]()#+-.!|$~<>:" else char for char in text)
