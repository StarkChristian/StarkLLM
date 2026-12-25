# App Store pictures: manifest

The pictures themselves are not in the repository (the repository is public, and they can be made again at any time
with `mobile/ios/scripts/store-screenshots.sh`). This folder is where the script's pictures go; `.gitignore` keeps them
out of git.

- Taken from commit `5b95aa5e` (branch `ios/release-demo`, #490), in the Simulator, from the demo.
- Archive: `ios-store-screenshots-5b95aa5e.zip` on the LAN media server (`/en/`), 25,744,306 bytes,
  SHA-256 `813de16b70ed81b53ca06d2e018b02fa3229eaecdbb44cfa51f83793c34702c4`. It has `SHA256SUMS` inside.
- iPhone 6.9" (`iphone-6.9-*`, 1320 x 2868, iPhone 18 Pro Max simulator) and iPad 13" (`ipad-13-*`, 2064 x 2752,
  iPad Pro 13-inch M5 simulator). App Store Connect accepts 6.9" alone, so there is no 6.5" set.
- Five screens each: 1 home, 2 a chat with its sources, 3 deadlines, 4 this PC, 5 pairing with "Try the demo".
  JPEG, quality 78. One folder per App Store locale; `fa/` is for the website (the App Store has no Persian).

Nothing is uploaded to App Store Connect without the owner's yes.

## SHA-256 per picture

```
1d3bf6db5642d6c362b5f84d7e2596f2a39a39ad3e5ef2a5843aa56c354d51a6  ar-SA/ipad-13-1-home.jpg
d5fbacf91c6503a46bc60d9cbe1fadb55c68cbcd6acb66f003e32385ff06cb25  ar-SA/ipad-13-2-chat.jpg
d7e61b504b263d249acb9850c599bc3b15cd7a6a25e87e2e716d1a18a6e23807  ar-SA/ipad-13-3-deadlines.jpg
c3b629c6083d0004bd8ce274501721e4aad0d305a34012fd70b65d1f6d74d7e7  ar-SA/ipad-13-4-this-pc.jpg
b6a3a0ce4a7926c7c53561a61cf3858daf1c3066223be4afeebadaaa688de90d  ar-SA/ipad-13-5-pairing.jpg
29db9539fe3d14249b5e35d161dd5ed55f1cb7adeaf3170856141dc549d25194  ar-SA/iphone-6.9-1-home.jpg
79a854e793deb99799b1bd13b601fb57074a19503139a43700848529a22dc221  ar-SA/iphone-6.9-2-chat.jpg
91f17ff539eef17c364e5d0f8fc43b4d41d0fed8bc87445c17776f396489f66e  ar-SA/iphone-6.9-3-deadlines.jpg
75f15c463ea18e441d59a44ac243db88deee04c0dbeb3173882893b4822c50ba  ar-SA/iphone-6.9-4-this-pc.jpg
30b83e55a882fa006d739b39274b1bd5b4667588182ebb54ed25287454f5077c  ar-SA/iphone-6.9-5-pairing.jpg
5a995994d7b5a0b6eb0016b0819623462843d374f6e0201dda24320e77400183  de-DE/ipad-13-1-home.jpg
7bb9151848cccbeb7385487d949787d584a6286e42407a74e1c8e28156e2a5c7  de-DE/ipad-13-2-chat.jpg
7510fb015bbd5b74f3266cd96f17f684151e9f37b221ac74a532733f5d6758b3  de-DE/ipad-13-3-deadlines.jpg
f28945b8241542acfd823053914a1e75f1d623d32bdbc932790f966ecccd506e  de-DE/ipad-13-4-this-pc.jpg
5527a1c53e9f498455cd13addf16bcda4fa3cd0d075ed65bb0f90fb3ddc6c9f3  de-DE/ipad-13-5-pairing.jpg
5ce65953d639bc379b48b0aaa42f70d0734b6f08318a960122da744e648fd022  de-DE/iphone-6.9-1-home.jpg
f4c187d4ec7a3470c445e5eb9c2ab0c00057912567fd8adafb45fd4e5f570f1e  de-DE/iphone-6.9-2-chat.jpg
3db1f5c5998d4c49dfa1cd20b3a017fa542fa4cb92663d4715f03e99bf92907d  de-DE/iphone-6.9-3-deadlines.jpg
6b7d887a4736ee94a65a9addaecaa0f287223d84db13e7b115c4df4147ce2059  de-DE/iphone-6.9-4-this-pc.jpg
da61f372082f4f32255eca4e67387f1262f73338ea49c26e011bee162118b998  de-DE/iphone-6.9-5-pairing.jpg
5272592251733aacf399973dd22d23f4736d2c904a923e243d3e2439d9a793cb  en-US/ipad-13-1-home.jpg
13270ffdc3c1e7f563efb0b495796ce53345c93a6a7ba4ebb7dfb772040d8491  en-US/ipad-13-2-chat.jpg
0fb153fa35297a8fd3dc2717db788e57f38199e15064093b0fa440dc10d0bff0  en-US/ipad-13-3-deadlines.jpg
73cdc3a9c62d6d7828202004bb6420f564ffe07e1d78c38946585daf7c18cfa6  en-US/ipad-13-4-this-pc.jpg
e0612f82b1117ddd33bee94f3462002f24ddec58f6a687039ce7d703419c6624  en-US/ipad-13-5-pairing.jpg
2b9a8f7dff6cd0840f612c6f0f78c84df225db5b42bbe5d1399d29a21d4acdf4  en-US/iphone-6.9-1-home.jpg
aef4124b70722c5c9a71a831f505dbdfc1152aaea6faa08b91c47d044ab73be3  en-US/iphone-6.9-2-chat.jpg
c95511dc74cc0347c70b724d34f39c04c8e543bd490ac109c581a10b773c3cea  en-US/iphone-6.9-3-deadlines.jpg
2a68b7fe2ebbeb509ad96912ece921e7b7267132214878876024bff3fd9fd11b  en-US/iphone-6.9-4-this-pc.jpg
ab1231829f67c64d515bbbe6505e8d2fa439abef9fea58f4a9d1bed4eed008eb  en-US/iphone-6.9-5-pairing.jpg
ea519db0caf958086855f6a1d28853031ddf81c4d8468c8d50074e1e7e2548ca  es-ES/ipad-13-1-home.jpg
e1e2667138f8a8a5204d7dfaa6051eeea5b4af6a3d8f14d3345fbe788dae13f3  es-ES/ipad-13-2-chat.jpg
bbbb5187f2841d8f41e37960b6342b8761090578d8ceac712111cee9c147eb69  es-ES/ipad-13-3-deadlines.jpg
48ead20758c97b7b05728e13d01264a8a4551fed449a5321e9cefa7091bed1a6  es-ES/ipad-13-4-this-pc.jpg
c8aabbdfcf80d1b9f8b4ad5ddd1fdf0125185eca1f6b786acb305977c57a5b11  es-ES/ipad-13-5-pairing.jpg
1eda6c28b04cfcd2dda03a21187bf0d82b03f70e8369695bce034bf7f3f39053  es-ES/iphone-6.9-1-home.jpg
ec298d7ba8348652e7774ecb84a3ec8f2ebf17dcca3b17012d71cb4eefbeb301  es-ES/iphone-6.9-2-chat.jpg
4c479f0f91e2e405f05630c4ab5514bcf14d4321739137818429e4db5dffa75b  es-ES/iphone-6.9-3-deadlines.jpg
3633aad4259253a0b713330746111e513c1fbfe90c06fd82aa9adebcbee64a88  es-ES/iphone-6.9-4-this-pc.jpg
890dffcfc6d9c36df1330d5de88e5c5ffcfc03a1dd90f7880533cd8df615b1b8  es-ES/iphone-6.9-5-pairing.jpg
fb0a48db87e128ce428cfef8fc6c06ac301f262dbc9275e7ef63cb472a3d92c4  fa/ipad-13-1-home.jpg
35711a4f34a5a30a6f75f0080d8ddd396b33882a4ff7b6beede12fd19e5a5dd9  fa/ipad-13-2-chat.jpg
8f4774cd2b3c6c813e929b22fca248818a536074fbafddfa09ab9834b64f9cd1  fa/ipad-13-3-deadlines.jpg
a89d79eb7448d7698228d9c76c08aca3bdab16fe3184aba4a9980d848a3877e4  fa/ipad-13-4-this-pc.jpg
815671f8c2d73ea868c19da191b523f87bf398397345601089a9c300e7e0868d  fa/ipad-13-5-pairing.jpg
6fd4232bc0322954577ac3eef0fcb24b3bb7e5bb8b0788d00a7491f6b1151868  fa/iphone-6.9-1-home.jpg
810362e488df01e139dd975a262ba52f3d15e0243ee93c6fa37945b048621231  fa/iphone-6.9-2-chat.jpg
086e9d850040b61cccbdaeff8e67f9adb4d0a94772262fc6eec04d6be7faf0d0  fa/iphone-6.9-3-deadlines.jpg
fcbb4609132c793d2aa01a1fdd8b1f8193ff5dd519e995e6efc0679da5394504  fa/iphone-6.9-4-this-pc.jpg
54696b4c8a2740bde421a47385b04993f6f4cf9076249527490b54c6a354585e  fa/iphone-6.9-5-pairing.jpg
0324c927f8705d4fd8d8f8e7bb39fa23dc9278a606d17d4adf78f37fe8031f81  fr-FR/ipad-13-1-home.jpg
6ee580f36eac98af500b4bf6ad651149e29061c36c8d8ba57401373e65264451  fr-FR/ipad-13-2-chat.jpg
d7d4074e88d21eec150aac9f96744261f245662a695cae600fdf72079c235eba  fr-FR/ipad-13-3-deadlines.jpg
75a30fa60395d1da5389ffb2c948d7807862b60b20b5a2d405c9ceb050191116  fr-FR/ipad-13-4-this-pc.jpg
5a2c89cb1557cae5c61e76720bae00d4e9c7c6a176e1e2cf5f2ed59c6c079b71  fr-FR/ipad-13-5-pairing.jpg
6edd01f01ff41914778ea89139bf20530552801cdc188f1dcc459af2d50154ad  fr-FR/iphone-6.9-1-home.jpg
d3d6927b386c4c56ec4f226201cfdae420508815c3eec73ff74d2708826082e2  fr-FR/iphone-6.9-2-chat.jpg
b5dfe074d3381c85abc0488c7bb39e69210e567a348251567f8f0a3e87c93e83  fr-FR/iphone-6.9-3-deadlines.jpg
8cceb7f2d2c5457ca8b6f8be2205edec737c690480473c4096e502e98adecb72  fr-FR/iphone-6.9-4-this-pc.jpg
cf43337e2c2d5e916928d951946574280a934154d5dea8bddf73ef6e73ec592e  fr-FR/iphone-6.9-5-pairing.jpg
0c54599dd2873c9063264df3c40b03ea73e15275c20c6cea4b7f2067e6210379  it/ipad-13-1-home.jpg
8e306b64a08108468b6f1f0ea16e720f82b3199b0321f4b8b0299f30542cadd9  it/ipad-13-2-chat.jpg
6595aa4748cd906f34c5680b586c64b9f76af52fdfaa506b48edc6562fbdc5cc  it/ipad-13-3-deadlines.jpg
f572d0f8b9bca3d7a862f8fe09be3016c9b497b65a82acb8f3e734c450b130e9  it/ipad-13-4-this-pc.jpg
45a446c94ddfe9d4344ebae6f98cd423f614e46dd2fcc8d8fc96c34af4d68630  it/ipad-13-5-pairing.jpg
01c00967736a57d135dbf48fbf403a96bad6cb87b29086fe30d9689d9c80d283  it/iphone-6.9-1-home.jpg
23ba32bab6ef4b6937abb21f6f86fb3e3e40ab780eef4d48632dbcc265a8e56a  it/iphone-6.9-2-chat.jpg
18c4037f33815f54766175704ac4bdbb132cac29d9c716819eaa3925a594f830  it/iphone-6.9-3-deadlines.jpg
a65a39bcea4dde9327b76e1a7428c6f2e289daf00ce4ae240f3e4a31d7a77f92  it/iphone-6.9-4-this-pc.jpg
1a799b1811e82d053c50bccb6f9f5c54b34d16cd210106a215bb90f0333690a8  it/iphone-6.9-5-pairing.jpg
fb004b18998fbb194ab899fd0d03d64690edae912f435166984f6e1bf55349ce  ja/ipad-13-1-home.jpg
078ab27e992b268e7e6f16eb5dfa232bdceb614f05df04eb8c0bc4e4f17d9c55  ja/ipad-13-2-chat.jpg
665a320a21cee72b12c7010488110404e95ecbf14e0ca819af5f4bffffbe5f9c  ja/ipad-13-3-deadlines.jpg
11831305357680ad2497b88b570020d44a8eb510a23ce4d10ee23392a50a652c  ja/ipad-13-4-this-pc.jpg
48b5b1b4dde81de78c37e171da97da1028c89e32bf73d0687b3469331efe03da  ja/ipad-13-5-pairing.jpg
81df1fa83a691cc1606e223ae6eb27ebe5f89666f0378800cc1a38c1d6121598  ja/iphone-6.9-1-home.jpg
f4c309f4fedb787c81893f4fcbb8c5f4176fbc891cb433b4e0df2105815674a1  ja/iphone-6.9-2-chat.jpg
5c63c575d0fe970488c90963bf78fbf1e7f25d81ce736b0f6d0d9153b3877f6e  ja/iphone-6.9-3-deadlines.jpg
d43d081a7b9847740f013c021c123bb6fc49f0e4e47c2fc887b543df0d0ea49f  ja/iphone-6.9-4-this-pc.jpg
3889754af7058d28952173ff3569fe2cb68fd45220dc09c3b97a67b4b6253566  ja/iphone-6.9-5-pairing.jpg
9e5851fa496fe7ddf1daca1d7aa88e5e91c15fabdccfef53e8712d846d120dda  tr/ipad-13-1-home.jpg
ceb976e45ae631d9ffbae5d64d3524ad76698a3c4603aa284de6dfe5b207921c  tr/ipad-13-2-chat.jpg
87a025bf93b0e89caaf83bea5cfcadb03e7d4aa9686146c8ea827c41cf11f7e1  tr/ipad-13-3-deadlines.jpg
70622bc4d37e0f474259d2493565454c73852d76b9846deb6f1c1a39b1f6efc6  tr/ipad-13-4-this-pc.jpg
cdc3e4fb48b98ffb76207d039b05b82051c2804b243057854af1e97e6bf2b009  tr/ipad-13-5-pairing.jpg
c05c188326caaad91e9eb7d225d1332927fcf7e39a1118b442af7188838fe30b  tr/iphone-6.9-1-home.jpg
942dff7f1eccb0d95a02450b9953edafb89918968fc5b48e9618ab270941afec  tr/iphone-6.9-2-chat.jpg
509969bb41f2a2af52065a34507622395d287c1d6b7147701a72168979775b57  tr/iphone-6.9-3-deadlines.jpg
6789a1c73a39b1944efd057381a666a394697c704e8de0cb777d54513f1de919  tr/iphone-6.9-4-this-pc.jpg
ea7efcae82236736b6401b615fb41742877cecf5566b65a4a1b47b79f8a70c04  tr/iphone-6.9-5-pairing.jpg
8308fb8c867431fe36e918a5c59d55369f48e1812906b088aa6bef129e2b29b0  zh-Hans/ipad-13-1-home.jpg
b85de7fcf33c08a49d4bbf19b7a2f31bee8a9c37aa3a7e8beced1762b9c5df2a  zh-Hans/ipad-13-2-chat.jpg
a0479f288bfec33216abeca89d17d1e6fa15382aad5ae1e9e27df8001493e1d0  zh-Hans/ipad-13-3-deadlines.jpg
6b8df1d47b340b84c46f7de639ae3124790848bbd57d9cb9f70ce5cc3b211f29  zh-Hans/ipad-13-4-this-pc.jpg
50969147d41d8deff2f6a318b3587ef3785f16efdd690412585db651f74fb046  zh-Hans/ipad-13-5-pairing.jpg
7e57f6c16cf07cabc2db91b656814ef0b94154fa950222ad73ca8d85928ff760  zh-Hans/iphone-6.9-1-home.jpg
dc807c8df820020e20814071a4156ad42a63a6ca178b19d4ab2a525717499a4e  zh-Hans/iphone-6.9-2-chat.jpg
dc9d8684a2d52d2d46f01bba331a251614547c0116ed1ecc340978bfdc28c5a8  zh-Hans/iphone-6.9-3-deadlines.jpg
e7acec2bc904190ee4b8bca923bf73940de26d4594aaf245f3b6d63af9d6ac91  zh-Hans/iphone-6.9-4-this-pc.jpg
1a3514e4743fc8cca90c641e1aea5213ad03d82d3da1731184bb7c6433f95ec6  zh-Hans/iphone-6.9-5-pairing.jpg
```
