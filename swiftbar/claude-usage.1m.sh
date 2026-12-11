#!/bin/bash
# <xbar.title>Claude usage</xbar.title>
# <xbar.version>v1</xbar.version>
# <xbar.author>claude-imgwatch</xbar.author>
# <xbar.desc>Claude plan usage (5-hour session, 7-day week) from Claude Code's status line.</xbar.desc>
# <xbar.dependencies>claude-usage (claude-imgwatch repo)</xbar.dependencies>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.refreshOnOpen>true</swiftbar.refreshOnOpen>
#
# SwiftBar plugin: install.sh links this file into SwiftBar's plugin folder. It runs every minute
# (the .1m. in the name), on opening the menu, and whenever the claude-usage status line sees new
# numbers. Title style: CLAUDE_USAGE_SWIFTBAR_TITLE=labels|compact|session|icon in ~/.config/imgwatch/config.
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
exec "$here/../bin/claude-usage" swiftbar
