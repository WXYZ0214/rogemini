# 地圖 Server Generator

This is a tool to generate files that are hard to manually 創造.

## How to 跑
### Linux
Run `make tools`.
This creates a 新的 binary called `map-server-generator`.

It 能 be ran with: `./map-server-generator`

### Windows
It 能 be ran with `./map-server-generator.exe`, 或 with the provided `.bat` files.

## Available options
On Linux, prefix with `--`

On Windows, prefix with `/`

option | feature
---|---
`generate-navi` | 創造 navigation files
`generate-reputation` | 創造 reputation bson files
`generate-itemmoveinfo` | 創造 itemmoveinfov5.txt


