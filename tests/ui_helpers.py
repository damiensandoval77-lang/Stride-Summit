"""Follow visible disclosure controls without opening unrelated app sections."""


def wait_local_writes(page, timeout_ms=8000):
    """Drain already queued app saves before a sequential test continues.

    A native click can return before the app acquires its Web Lock. Queueing an
    empty callback on that exact lock waits for prior mutations and their UI
    updates without changing app data or suppressing save failures. Long file,
    image, crypto, and cloud operations still need their explicit outcome waits.
    Never use this helper between actions intended to contend in a race test.
    """
    page.evaluate("""async timeout => {
      if (typeof navigator.locks?.request !== 'function')
        throw Error('The browser does not provide the app local-write lock');
      const controller = new AbortController();
      const deadline = setTimeout(() => controller.abort(), timeout);
      try {
        await navigator.locks.request('stride-summit-local-write-v1',
          {mode:'exclusive', signal:controller.signal}, () => {});
      } catch (error) {
        if (error.name === 'AbortError')
          throw Error('Timed out waiting for the app local-write lock');
        throw error;
      } finally {
        clearTimeout(deadline);
      }
    }""", timeout_ms)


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
