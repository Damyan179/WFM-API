# Changelog

## v1.1.0

### New
- **Relics tab**: pick a Prime component and see every relic that drops it, with rarity and the Intact and Radiant drop chances. Columns are sortable. The data comes from the community copy of Warframe's drop tables (drops.warframestat.us), downloaded once and cached for 24 hours. It is not warframe.market data.

### Changed
- **Calculate prices**: every order now gets a proposed price, even when it already matches the current one. Ticked orders are re-sent on Apply, which means one update request per order.

### Fixed / internal
- Relic data loading skips malformed entries in the drop file instead of failing.
- New offline tests for relic lookup, caching, and the offline fallback.

## v1.0.0
- First usable version of the app: desktop UI, shared core, repricing with preview, add and edit orders.
