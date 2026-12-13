"""Follow visible disclosure controls without opening unrelated app sections."""


def reveal(locator):
    """Open only closed details containing this target, outermost first.

    Native summary clicks exercise the same path as the user. This deliberately
    does not force-click, modify the DOM, or choose a different application view.
    """
    locator.wait_for(state='attached')
    for _ in range(8):
        closed = locator.locator('xpath=ancestor::details[not(@open)]')
        if not closed.count():
            locator.wait_for(state='visible')
            return locator
        closed.first.locator(':scope > summary').click()
    raise AssertionError('Disclosure nesting exceeded the supported user path')


def open_panel(page, panel_id):
    panel = page.locator('#'+panel_id)
    reveal(panel.locator(':scope > summary'))
    if panel.get_attribute('open') is None:
        panel.locator(':scope > summary').click()
    return panel


def quote_snapshot(page):
    """Read the displayed attribution; do not follow its external source link."""
    return {
        'id': page.locator('#daily-motivation').get_attribute('data-quote-id'),
        'text': page.locator('#daily-quote').inner_text().strip().removeprefix('“').removesuffix('”'),
        'author': page.locator('#quote-source').inner_text().strip().removeprefix('— '),
        'source': page.locator('#quote-source').get_attribute('href'),
    }
