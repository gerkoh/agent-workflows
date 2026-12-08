-- Exported Rex configuration (~/.config/rex/init.lua)
-- Install with: just install rex
-- Reload inside Rex with: ctrl+b > r

rex.mode("repeat", { exclusive = true })
rex.bind("ctrl+b>ctrl+r", "client.mode.enter", { name = "repeat" })
rex.bind("repeat/enter", "client.mode.exit")
rex.bind("repeat/escape", "client.mode.exit")

rex.bind("ctrl+b>shift+\\", "pane.split", { direction = "right" })
rex.bind("ctrl+b>-", "pane.split", { direction = "down" })
rex.bind("ctrl+b>r", "client.config.reload")

rex.bind("ctrl+b>j", "pane.resize", { amount = 5, direction = "down" })
rex.bind("ctrl+b>k", "pane.resize", { amount = 5, direction = "up" })
rex.bind("ctrl+b>l", "pane.resize", { amount = 5, direction = "right" })
rex.bind("ctrl+b>h", "pane.resize", { amount = 5, direction = "left" })
rex.bind("ctrl+b>m", "pane.zoom")
rex.bind("repeat/m", "pane.zoom")

rex.bind("alt+cmd+right", "client.tab.next")
rex.bind("alt+cmd+left", "client.tab.previous")
