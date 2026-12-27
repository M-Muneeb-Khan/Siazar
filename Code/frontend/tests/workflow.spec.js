import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

const fixture = (kind) => fileURLToPath(new URL(`../../fixtures/${kind}.csv`, import.meta.url))

async function downloadText(page, name, filename) {
  const response = page.waitForEvent('download')
  await page.getByRole('link', { name }).click()
  const download = await response
  expect(download.suggestedFilename()).toBe(filename)
  return (await readFile(await download.path(), 'utf8')).replaceAll('\r\n', '\n')
}

test('fictional sample can be reviewed, downloaded and reopened', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Try sample data' }).click()
  await expect(page.getByRole('heading', { name: 'Map columns' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Current inventory CSV preview' })).toContainText('00124')
  await expect(page.getByRole('region', { name: 'Supplier update CSV preview' })).toContainText('Product Code')
  await page.getByRole('button', { name: 'Compare files' }).click()

  const results = page.getByRole('region', { name: 'Comparison results table' })
  const approved = results.getByRole('checkbox', { name: 'Approve 00124' })
  await expect(approved).not.toBeChecked()
  await expect(results.getByRole('checkbox', { name: 'Approve S-005' })).toBeDisabled()
  await expect(results.getByRole('checkbox', { name: 'Approve S-006' })).toBeDisabled()
  await results.getByRole('row', { name: /S-006/ }).getByText('Source details').click()
  await expect(results.getByText('Supplier update, line 7')).toBeVisible()

  await page.getByRole('combobox', { name: 'Filter by classification' }).selectOption('changed')
  await expect(results.locator('tbody tr')).toHaveCount(2)
  const search = page.getByRole('searchbox', { name: 'Search by SKU' })
  await search.fill('001')
  await expect(results.locator('tbody tr')).toHaveCount(1)
  await approved.click()
  await expect(approved).toBeChecked()
  await expect(page.getByText('1 approved', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Finalize run' }).click()
  const dialog = page.getByRole('dialog', { name: 'Finalize this run?' })
  await expect(dialog).toContainText('1 approved change')
  await expect(dialog.getByRole('button', { name: 'Cancel' })).toBeFocused()
  await dialog.getByRole('button', { name: 'Finalize run' }).click()

  const original = await readFile(fixture('inventory'), 'utf8')
  const expectedInventory = original.replace('00124,Desk Lamp,19.99,10,Lighting', '00124,Desk Lamp,21.49,8,Lighting')
  expect(await downloadText(page, 'Updated inventory', 'inventory.csv')).toBe(expectedInventory)
  const exceptions = await downloadText(page, 'Exceptions report', 'exceptions.csv')
  expect(exceptions).toContain('supplier,6,S-006,')
  expect(exceptions).toContain('supplier,7,S-006,')
  expect(exceptions).toContain('supplier,8,NEW-01,')
  expect(exceptions).toContain('inventory,5,S-004,')

  await page.reload()
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('button', { name: 'History' }).click()
  const run = page.getByRole('row', { name: /inventory.csv.*Finalized/ })
  await run.getByRole('button', { name: 'inventory.csv' }).click()
  await expect(page.getByRole('heading', { name: 'Reconciliation finalized' })).toBeVisible()
  await expect(page.getByRole('checkbox', { name: 'Approve 00124' })).toBeDisabled()
  expect(await downloadText(page, 'Updated inventory', 'inventory.csv')).toBe(expectedInventory)
  expect(await downloadText(page, 'Exceptions report', 'exceptions.csv')).toBe(exceptions)
})

test('narrow viewport supports labelled uploads, keyboard review and error recovery', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  const inventory = page.getByLabel('Choose current inventory CSV')
  const supplier = page.getByLabel('Choose supplier update CSV')
  await expect(page.getByRole('heading', { name: 'New reconciliation' })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(inventory).toBeFocused()
  await inventory.setInputFiles({
    name: 'malformed.csv', mimeType: 'text/csv', buffer: Buffer.from('SKU,Price,Stock\nA,"1,2\n'),
  })
  await expect(page.getByRole('alert')).toContainText('Invalid CSV')
  await expect(page.getByRole('button', { name: 'Map columns' })).toBeDisabled()
  await inventory.setInputFiles(fixture('inventory'))
  await expect(page.getByText('6 rows', { exact: false })).toBeVisible()
  await expect(supplier).toBeEnabled()
  await supplier.setInputFiles(fixture('supplier'))
  const mapButton = page.getByRole('button', { name: 'Map columns' })
  await expect(mapButton).toBeEnabled()
  await mapButton.press('Enter')

  const mapping = page.getByRole('region', { name: 'Supplier update', exact: true })
  const stock = mapping.getByRole('combobox', { name: 'Stock' })
  const compare = page.getByRole('button', { name: 'Compare files' })
  await stock.selectOption('New Price')
  await expect(compare).toBeDisabled()
  await expect(page.getByRole('alert')).toContainText('different column')
  await stock.selectOption('Available')
  await expect(compare).toBeEnabled()
  await compare.press('Enter')
  await expect(page.getByRole('heading', { name: 'Review changes' })).toBeFocused()

  const results = page.getByRole('region', { name: 'Comparison results table' })
  await expect(results).toBeVisible()
  expect(await results.evaluate((table) => table.scrollWidth > table.clientWidth)).toBe(true)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)

  const approve = results.getByRole('checkbox', { name: 'Approve 00124' })
  await approve.focus()
  await page.keyboard.press('Space')
  await expect(approve).toBeChecked()
  await expect(approve).toBeFocused()
  await expect(page.getByText('1 approved', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: /Approve all 2 changes/ }).click()
  await expect(page.getByText('2 approved', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Finalize run' }).click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Review changes' })).toBeVisible()
})
