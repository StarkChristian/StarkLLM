# DRAFT - the Mac version of StarkLLM does not exist yet. Do not publish this cask before a release carries the Mac
# files StarkLLM-v<version>-mac-arm64.dmg and StarkLLM-v<version>-mac-x64.dmg (signed with a Developer ID and
# notarized by Apple). It is meant for our own tap, the future repository StarkChristian/homebrew-tap
# (Casks/starkllm.rb), so that "brew install --cask starkchristian/tap/starkllm" works. See README.md next to it.
#
# For a release: set version, and both sha256 values from the release (SHA256SUMS or the digest GitHub shows per file).
# The zeros below are placeholders: brew refuses to install while they do not match the file.
cask "starkllm" do
  arch arm: "arm64", intel: "x64"

  version "2.7.0"
  sha256 arm:   "0000000000000000000000000000000000000000000000000000000000000000",
         intel: "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/StarkChristian/StarkLLM/releases/download/v#{version}/StarkLLM-v#{version}-mac-#{arch}.dmg",
      verified: "github.com/StarkChristian/StarkLLM/"
  name "StarkLLM"
  desc "Private AI assistant for your own documents, running on your Mac"
  homepage "https://starkllm.com/"

  livecheck do
    url :url
    strategy :github_latest
  end

  auto_updates true
  depends_on macos: ">= :monterey"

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
