// The desktop list lives in a modal. Narrow layouts keep the inline library.
// Scope the click to the catalog because recent devices repeat the same IDs.
export async function selectPublicDevice(ui, device, {timeout} = {}) {
  const opener = ui.locator('#openDevicePicker');
  if (await opener.isVisible()) {
    if (!await ui.locator('#devicePickerDialog').isVisible()) await opener.click({timeout});
  } else if (!await ui.locator('#deviceLibrary').evaluate(el => el.open)) {
    await ui.locator('#deviceLibrarySummary').click({timeout});
  }
  await ui.locator(`#deviceNav button[data-device-id="${device}"]`).click({timeout});
}
