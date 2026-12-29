# The cask for our own tap, the repository StarkChristian/homebrew-tap (Casks/starkllm.rb), so that
# "brew install --cask starkchristian/tap/starkllm" works. See README.md next to it.
#
# This copy is the template: version and sha256 are placeholders. packaging/homebrew/update.py <version> fills them
# from the GitHub release (the file StarkLLM-v<version>-mac-arm64.dmg, signed with the Developer ID of Christian Stark
# and notarized by Apple). brew refuses to install while the sha256 does not match the file.
cask "starkllm" do
  version "0.0.0"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/StarkChristian/StarkLLM/releases/download/v#{version}/StarkLLM-v#{version}-mac-arm64.dmg",
      verified: "github.com/StarkChristian/StarkLLM/"
  name "StarkLLM"
  desc "Private AI assistant for your own documents, running on your Mac"
  homepage "https://starkllm.com/"

  livecheck do
    url :url
    strategy :github_latest
  end

  # Apple silicon and macOS 15 or newer (desktop/package.json: arch arm64, minimumSystemVersion 15.0).
  # The Mac app does not install updates by itself, so "brew upgrade" brings new versions: no auto_updates here.
  depends_on arch: :arm64
  depends_on macos: ">= :sequoia"

  app "StarkLLM.app"

  # electron-builder appId com.starkllm.desktop, productName StarkLLM
  zap trash: [
    "~/Library/Application Support/StarkLLM",
    "~/Library/Caches/com.starkllm.desktop",
    "~/Library/Caches/com.starkllm.desktop.ShipIt",
    "~/Library/HTTPStorages/com.starkllm.desktop",
    "~/Library/Logs/StarkLLM",
    "~/Library/Preferences/com.starkllm.desktop.plist",
    "~/Library/Saved Application State/com.starkllm.desktop.savedState",
  ]
end
