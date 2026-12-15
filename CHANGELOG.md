# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
## [2026.12.0](https://github.com/wuwentao/midea_ac_lan/compare/v2026.11.0...v2026.12.0) (2026-12-15)

### Features
- **ac:** Expose optional defrost binary sensor [#1247](https://github.com/wuwentao/midea_ac_lan/pull/1247) by [@mattes1984](https://github.com/mattes1984) ([4e41188](https://github.com/wuwentao/midea_ac_lan/commit/4e4118850960dfaa7cde32d25cacb1473400000e))
- **ef:** Expose timer controls [#1271](https://github.com/wuwentao/midea_ac_lan/pull/1271) by [@wuwentao](https://github.com/wuwentao) ([a590dee](https://github.com/wuwentao/midea_ac_lan/commit/a590dee50a310923c2a55db5efa22dd3a97cf92d))
- **e1:** Add drying, storage duration and filter wash-time entities [#1248](https://github.com/wuwentao/midea_ac_lan/pull/1248) by [@chliny](https://github.com/chliny) ([976c306](https://github.com/wuwentao/midea_ac_lan/commit/976c30680b45d52d4700b8f7f700bf30587fc570))
- **tls:** Add udp-version 4 LAN control [#1277](https://github.com/wuwentao/midea_ac_lan/pull/1277) by [@wuwentao](https://github.com/wuwentao) ([8caa460](https://github.com/wuwentao/midea_ac_lan/commit/8caa460eb2c269b43b4d1ef5c11d61362a6c1498))
- **ci:** Add daily HACS download and star stats charts [#1282](https://github.com/wuwentao/midea_ac_lan/pull/1282) by [@wuwentao](https://github.com/wuwentao) ([4acb221](https://github.com/wuwentao/midea_ac_lan/commit/4acb2216b656935cb1ae4151302b718b21b17334))
- **stats:** Show release dates and drop the total-downloads chart [#1284](https://github.com/wuwentao/midea_ac_lan/pull/1284) by [@wuwentao](https://github.com/wuwentao) ([6141576](https://github.com/wuwentao/midea_ac_lan/commit/6141576894cda9d97c5ea34cc19d455f1c795532))
- **stats:** Inline release date with distinct label typography [#1286](https://github.com/wuwentao/midea_ac_lan/pull/1286) by [@wuwentao](https://github.com/wuwentao) ([810889a](https://github.com/wuwentao/midea_ac_lan/commit/810889ae8558b56502e106aaa1d00c5e1303f608))
- **c8:** Add beverage cooler support [#1280](https://github.com/wuwentao/midea_ac_lan/pull/1280) by [@jonaslpalma-br](https://github.com/jonaslpalma-br) ([02b21f1](https://github.com/wuwentao/midea_ac_lan/commit/02b21f1aba01b9fa5529e74d07764db180825247))
- **cloud:** Control TLS devices over the Midea cloud [#1279](https://github.com/wuwentao/midea_ac_lan/pull/1279) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([5bd1427](https://github.com/wuwentao/midea_ac_lan/commit/5bd14278d59230f265598ee9c5436d787de3bf5e))
- **ac:** Expose C1 group-five diagnostics as optional sensors [#1293](https://github.com/wuwentao/midea_ac_lan/pull/1293) by [@mattes1984](https://github.com/mattes1984) ([926d038](https://github.com/wuwentao/midea_ac_lan/commit/926d0383991a82dc8c9590c7b0248cf916d5549f))
- **a1:** Add filter cleaning reminder reset button [#1291](https://github.com/wuwentao/midea_ac_lan/pull/1291) by [@ziptbm](https://github.com/ziptbm) ([d0fdd9c](https://github.com/wuwentao/midea_ac_lan/commit/d0fdd9c202bf450cdcd6ea41623846da148068dd))
- **ca:** Add refrigerator mode switches [#1251](https://github.com/wuwentao/midea_ac_lan/pull/1251) by [@ARafaelSF](https://github.com/ARafaelSF) ([e73fce4](https://github.com/wuwentao/midea_ac_lan/commit/e73fce4267ecc82349f901df511edfd6196c9079))
- **switch:** Restore prompt tone state after restart [#1301](https://github.com/wuwentao/midea_ac_lan/pull/1301) by [@JorgeS15](https://github.com/JorgeS15) ([7fd96ef](https://github.com/wuwentao/midea_ac_lan/commit/7fd96ef4e06edee2d6cc7c55b2a2dfceb4fd713f))
- **ac:** Add independent airflow angle selects [#1303](https://github.com/wuwentao/midea_ac_lan/pull/1303) by [@wuwentao](https://github.com/wuwentao) ([8a753ae](https://github.com/wuwentao/midea_ac_lan/commit/8a753aebb0e07aeef544ee8ea881e6da08b2352d))
- **ac:** Expose optional outdoor fan actual speed sensor [#1305](https://github.com/wuwentao/midea_ac_lan/pull/1305) by [@mattes1984](https://github.com/mattes1984) ([0119745](https://github.com/wuwentao/midea_ac_lan/commit/0119745a21b9455800a158216e837512932ab468))

### Bug Fixes
- **release:** Include contributors in generated notes [#1254](https://github.com/wuwentao/midea_ac_lan/pull/1254) by [@wuwentao](https://github.com/wuwentao) ([fdff0c2](https://github.com/wuwentao/midea_ac_lan/commit/fdff0c2a984ad373de9aa033fa4be6ea33d39ceb))
- Redact cloud account/password in login logs and diagnostics export [#1255](https://github.com/wuwentao/midea_ac_lan/pull/1255) by [@wuwentao](https://github.com/wuwentao) ([5222a02](https://github.com/wuwentao/midea_ac_lan/commit/5222a02b134cdf218abe772d6bc81c242750de96))
- **tls:** Complete certificate setup flows [#1192](https://github.com/wuwentao/midea_ac_lan/pull/1192) by [@wuwentao](https://github.com/wuwentao) ([cb5c701](https://github.com/wuwentao/midea_ac_lan/commit/cb5c70178b25ca6e0b9bcf4f47187bd9837ca964))
- Restore the AC prompt tone after Home Assistant restarts [#1287](https://github.com/wuwentao/midea_ac_lan/pull/1287) by [@mvanhorn](https://github.com/mvanhorn) ([749a3f5](https://github.com/wuwentao/midea_ac_lan/commit/749a3f590da58a4d5a6522fab595774ed03225e3))
- **e1:** Complete dishwasher state translations [#1289](https://github.com/wuwentao/midea_ac_lan/pull/1289) by [@felix-windsor](https://github.com/felix-windsor) ([8cbf922](https://github.com/wuwentao/midea_ac_lan/commit/8cbf9220f9a4a82d1c0beda8ae87b3a6ed7f9a7a))
- Stop climate and water heater control entities churning recorder rows [#1298](https://github.com/wuwentao/midea_ac_lan/pull/1298) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([4a4f9d5](https://github.com/wuwentao/midea_ac_lan/commit/4a4f9d5c7bd0d8c492e73d013ffa81e0a4b11af7))
- **ac:** Preserve and expose Follow Me [#1304](https://github.com/wuwentao/midea_ac_lan/pull/1304) by [@wuwentao](https://github.com/wuwentao) ([958dea4](https://github.com/wuwentao/midea_ac_lan/commit/958dea45be11124e87e6ceccf1a8b2aa5e8279e4))
- **e2:** Expose verified water heater telemetry and controls [#1270](https://github.com/wuwentao/midea_ac_lan/pull/1270) by [@wuwentao](https://github.com/wuwentao) ([c2d78a2](https://github.com/wuwentao/midea_ac_lan/commit/c2d78a29a7e882b811b7d667a116d27c72645073))
- Restore optional legacy climate attributes [#1306](https://github.com/wuwentao/midea_ac_lan/pull/1306) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([7b8f580](https://github.com/wuwentao/midea_ac_lan/commit/7b8f580e1ef129006ba449d0fe653078bdfd42b2))
- **config-flow:** Handle account-bound credential fallbacks [#1278](https://github.com/wuwentao/midea_ac_lan/pull/1278) by [@wuwentao](https://github.com/wuwentao) ([2555cc0](https://github.com/wuwentao/midea_ac_lan/commit/2555cc0b5dbfe368318f48521fbb02b213345426))
- **entity:** Let Home Assistant generate entity IDs [#1314](https://github.com/wuwentao/midea_ac_lan/pull/1314) by [@wuwentao](https://github.com/wuwentao) ([b4970ac](https://github.com/wuwentao/midea_ac_lan/commit/b4970aca5768c94b31c6b635f979adcae653bdc1))
- **climate:** Honor AC Lua Fahrenheit lookup tables [#1260](https://github.com/wuwentao/midea_ac_lan/pull/1260) by [@wuwentao](https://github.com/wuwentao) ([1bca41d](https://github.com/wuwentao/midea_ac_lan/commit/1bca41dbd5f4816e9f25b43d32a226da41a2c629))
- **cloud:** Share login backoff across appliances [#1315](https://github.com/wuwentao/midea_ac_lan/pull/1315) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([0b1f5d5](https://github.com/wuwentao/midea_ac_lan/commit/0b1f5d53e4c56d894f561d7ff7a8244c9b5adecf))

### Refactor
- Await midea-lan asyncio device lifecycle [#1267](https://github.com/wuwentao/midea_ac_lan/pull/1267) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([66e93ee](https://github.com/wuwentao/midea_ac_lan/commit/66e93ee78e7fe140dc23ef0bf4b80a34a6434fb9))
- **cooking:** Sync function number attribute name [#1266](https://github.com/wuwentao/midea_ac_lan/pull/1266) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([de223e2](https://github.com/wuwentao/midea_ac_lan/commit/de223e2abe2bdaf4c4e00cd6b70a1037d4d74f8d))

### Documentation
- Add contributors to release changelog [#1253](https://github.com/wuwentao/midea_ac_lan/pull/1253) by [@wuwentao](https://github.com/wuwentao) ([9c4e5ed](https://github.com/wuwentao/midea_ac_lan/commit/9c4e5ed249a771033f5b9379a72a55995a42a3f6))
- Document unreleased midea-lan integration workflow [#1259](https://github.com/wuwentao/midea_ac_lan/pull/1259) by [@wuwentao](https://github.com/wuwentao) ([1c41c51](https://github.com/wuwentao/midea_ac_lan/commit/1c41c51aca0b24615b0d7d1f07686955cffb3dbb))
- **c3:** Fix comment about the instant_power0 unit [#1283](https://github.com/wuwentao/midea_ac_lan/pull/1283) by [@kmich](https://github.com/kmich) ([197ebcc](https://github.com/wuwentao/midea_ac_lan/commit/197ebcc2343b46bdf067ba19f0d81450e9df70ec))
- Add recorder database size and performance guide [#1299](https://github.com/wuwentao/midea_ac_lan/pull/1299) by [@wuwentao](https://github.com/wuwentao) ([e3d6442](https://github.com/wuwentao/midea_ac_lan/commit/e3d644253d7df4e6d868c839f37e79da96d66405))

### Miscellaneous Tasks
- Pin released midea-lan 2026.12.1 [#1317](https://github.com/wuwentao/midea_ac_lan/pull/1317) [**BREAKING**] by [@wuwentao](https://github.com/wuwentao) ([ff5b8d7](https://github.com/wuwentao/midea_ac_lan/commit/ff5b8d7f1e9cd474ffb2941db04ef798932f7cb7))
- Pin released midea-lan 2026.12.0 [#1318](https://github.com/wuwentao/midea_ac_lan/pull/1318) by [@wuwentao](https://github.com/wuwentao) ([eb76b0c](https://github.com/wuwentao/midea_ac_lan/commit/eb76b0c8be58a688f23982c3429df7dda99ea6cc))
## [2026.11.0](https://github.com/wuwentao/midea_ac_lan/compare/v2026.10.0...v2026.11.0) (2026-11-20)

### Features
- **translations:** Add 17 UI translation languages [#1207](https://github.com/wuwentao/midea_ac_lan/pull/1207) by [@wuwentao](https://github.com/wuwentao) ([c864d67](https://github.com/wuwentao/midea_ac_lan/commit/c864d6755e323a795fbeb90c46de263b0923749e))
- **ac:** Report hvac_action from compressor group data [#1221](https://github.com/wuwentao/midea_ac_lan/pull/1221) by [@cassus](https://github.com/cassus) ([a57622e](https://github.com/wuwentao/midea_ac_lan/commit/a57622ebed072d2cfa084dd97c61b51343f9b2cf))
- **humidifier:** Expose tank and tank_full attributes [#1203](https://github.com/wuwentao/midea_ac_lan/pull/1203) by [@X4rabas](https://github.com/X4rabas) ([8486c85](https://github.com/wuwentao/midea_ac_lan/commit/8486c854f89d0b5f6fd744bbb155a46142b452ee))
- **x13:** Expose the fan of fan-light models [#1145](https://github.com/wuwentao/midea_ac_lan/pull/1145) by [@zengyu-dev](https://github.com/zengyu-dev) ([629880c](https://github.com/wuwentao/midea_ac_lan/commit/629880c1aa8d0191e4a52f31e6cf9a92b80c68a3))
- **44:** Add smart panel entities [#1154](https://github.com/wuwentao/midea_ac_lan/pull/1154) by [@1021683053](https://github.com/1021683053) ([6fafccc](https://github.com/wuwentao/midea_ac_lan/commit/6fafccca39b980167cdbb2ee001730bcc782ed98))
- **ac:** Expose BB X11 humidify status and target humidity [#1187](https://github.com/wuwentao/midea_ac_lan/pull/1187) by [@yrwd999](https://github.com/yrwd999) ([05b561a](https://github.com/wuwentao/midea_ac_lan/commit/05b561a7bac2946803073316bcaf4316151423ec))
- **e1:** Add support model 760001EC - energy & water [#1144](https://github.com/wuwentao/midea_ac_lan/pull/1144) by [@Sergey-SRG](https://github.com/Sergey-SRG) ([1bf4d2e](https://github.com/wuwentao/midea_ac_lan/commit/1bf4d2ea7a2c48c33ea682015acb215948cb5387))
- **c3:** Add optional native 17100007 energy sensors [#1159](https://github.com/wuwentao/midea_ac_lan/pull/1159) by [@lavdrimismajili](https://github.com/lavdrimismajili) ([7691f49](https://github.com/wuwentao/midea_ac_lan/commit/7691f49f568ba55b4453522f225cf93a2cde41c7))
- **config-flow:** Show unsupport reason for unsupported devices [#1208](https://github.com/wuwentao/midea_ac_lan/pull/1208) by [@wuwentao](https://github.com/wuwentao) ([9583795](https://github.com/wuwentao/midea_ac_lan/commit/95837956ef94614d9e65b6608cd80e1607832574))
- **db:** Add v41 washer-dryer status entities [#1205](https://github.com/wuwentao/midea_ac_lan/pull/1205) by [@Cerso](https://github.com/Cerso) ([7a9523d](https://github.com/wuwentao/midea_ac_lan/commit/7a9523d304e22b516d31e71a98ad206b06c7fb1d))
- **ac:** Add aux_heat_mode select for electric aux heat (PTC) [#1150](https://github.com/wuwentao/midea_ac_lan/pull/1150) by [@wuwentao](https://github.com/wuwentao) ([92ee0fe](https://github.com/wuwentao/midea_ac_lan/commit/92ee0fe19ae4696592045b855b0a158689f76e5d))
- **a1:** Expose group-one telemetry in Home Assistant [#1231](https://github.com/wuwentao/midea_ac_lan/pull/1231) by [@wuwentao](https://github.com/wuwentao) ([5968d67](https://github.com/wuwentao/midea_ac_lan/commit/5968d6748209c4feb9fb071d4c5d747deb5f9ad6))
- Add 0x10 Power Appliance device support [#1210](https://github.com/wuwentao/midea_ac_lan/pull/1210) by [@wuwentao](https://github.com/wuwentao) ([19713cb](https://github.com/wuwentao/midea_ac_lan/commit/19713cb176d5aa0ff57c3645a95eb4c100fd7eaa))
- Add 0x17 clothes-drying rack device support [#1209](https://github.com/wuwentao/midea_ac_lan/pull/1209) by [@wuwentao](https://github.com/wuwentao) ([934349c](https://github.com/wuwentao/midea_ac_lan/commit/934349c41a0b5df2ae8c217f5eb68475191b4c03))
- Add 0x14 Electric Curtain device support [#1211](https://github.com/wuwentao/midea_ac_lan/pull/1211) by [@wuwentao](https://github.com/wuwentao) ([4ab8c1b](https://github.com/wuwentao/midea_ac_lan/commit/4ab8c1b4440f760ffebe17249d53c2be8e6369d8))
- **fd:** Expose wet-pad drying control [#1238](https://github.com/wuwentao/midea_ac_lan/pull/1238) by [@wuwentao](https://github.com/wuwentao) ([bb71d29](https://github.com/wuwentao/midea_ac_lan/commit/bb71d2933f23439c6714cd4f964b1847e26ef23c))
- Add 0xE7 Steam Cooking Appliance device support [#1212](https://github.com/wuwentao/midea_ac_lan/pull/1212) by [@wuwentao](https://github.com/wuwentao) ([4ef74cd](https://github.com/wuwentao/midea_ac_lan/commit/4ef74cd9e4d64d5ea53d847fd87e08fd0a08ead8))
- Add 0xEB Warming Cooking Appliance device support [#1213](https://github.com/wuwentao/midea_ac_lan/pull/1213) by [@wuwentao](https://github.com/wuwentao) ([89cb5d1](https://github.com/wuwentao/midea_ac_lan/commit/89cb5d1f7feca19110cd1e17506650a89bcd09fc))
- Add 0x9A Microwave Steam-Bake Oven device support [#1214](https://github.com/wuwentao/midea_ac_lan/pull/1214) by [@wuwentao](https://github.com/wuwentao) ([f62de3f](https://github.com/wuwentao/midea_ac_lan/commit/f62de3fcd9acfc6c89a59ea87a1184c3bf009373))
- Add 0xB2 Steam Box device support [#1215](https://github.com/wuwentao/midea_ac_lan/pull/1215) by [@wuwentao](https://github.com/wuwentao) ([f765b15](https://github.com/wuwentao/midea_ac_lan/commit/f765b153a91e3cdf76dafa5818067782a877db70))
- Add 0xE9 Bread Maker device support [#1216](https://github.com/wuwentao/midea_ac_lan/pull/1216) by [@wuwentao](https://github.com/wuwentao) ([3383efb](https://github.com/wuwentao/midea_ac_lan/commit/3383efbb45bf8647f043166cd68e85c10b5b76cb))
- Add 0xF1 Tea Brewer device support [#1217](https://github.com/wuwentao/midea_ac_lan/pull/1217) by [@wuwentao](https://github.com/wuwentao) ([248bf1f](https://github.com/wuwentao/midea_ac_lan/commit/248bf1f6d2e105d28f83dccbe6c9eb026ac2d4b6))
- Add 0x70 Seasoning Dispenser device support [#1218](https://github.com/wuwentao/midea_ac_lan/pull/1218) by [@wuwentao](https://github.com/wuwentao) ([082d5c9](https://github.com/wuwentao/midea_ac_lan/commit/082d5c9c9ba42d3077ce7abbf78e5fe7897c021d))
- Add 0xEF Beverage Maker device support [#1219](https://github.com/wuwentao/midea_ac_lan/pull/1219) by [@wuwentao](https://github.com/wuwentao) ([a319067](https://github.com/wuwentao/midea_ac_lan/commit/a319067904b895b16e74fcd7cd515e96dd4af469))
- **b7:** Add smart gas stove device support [#1222](https://github.com/wuwentao/midea_ac_lan/pull/1222) by [@wuwentao](https://github.com/wuwentao) ([7955aed](https://github.com/wuwentao/midea_ac_lan/commit/7955aed463c6805250f8c2a1f565c1ce94a279d5))

### Bug Fixes
- Refresh time entities on mapped updates [#1181](https://github.com/wuwentao/midea_ac_lan/pull/1181) by [@wuwentao](https://github.com/wuwentao) ([2f4d42f](https://github.com/wuwentao/midea_ac_lan/commit/2f4d42f5358fd8ade3bbf63a758bd58eeff176b4))
- Support cloud coordinator config entries [#1185](https://github.com/wuwentao/midea_ac_lan/pull/1185) by [@wuwentao](https://github.com/wuwentao) ([add1f26](https://github.com/wuwentao/midea_ac_lan/commit/add1f2630d878001783550d2f9826430d1ede349))
- Use native temperature members on climate and water heater [#1189](https://github.com/wuwentao/midea_ac_lan/pull/1189) by [@marcoschicote](https://github.com/marcoschicote) ([9848e53](https://github.com/wuwentao/midea_ac_lan/commit/9848e53f1b4f03514d7d25a16f33513229e308f1))
- Show main branch coverage in badges [#1202](https://github.com/wuwentao/midea_ac_lan/pull/1202) by [@wuwentao](https://github.com/wuwentao) ([a2bc865](https://github.com/wuwentao/midea_ac_lan/commit/a2bc86526652a4ff44dd195b39b9a9b95a4717ef))

### Refactor
- Remove obsolete lifecycle compatibility [#1186](https://github.com/wuwentao/midea_ac_lan/pull/1186) by [@wuwentao](https://github.com/wuwentao) ([8da8fc1](https://github.com/wuwentao/midea_ac_lan/commit/8da8fc19c8c6c4e60691d41c171853686ded81ea))

### Documentation
- Explain project architecture and cloud support [#1166](https://github.com/wuwentao/midea_ac_lan/pull/1166) by [@wuwentao](https://github.com/wuwentao) ([015adce](https://github.com/wuwentao/midea_ac_lan/commit/015adce5628453320531b44faece77a75b50b859))
- Improve contribution templates and agent guidance [#1167](https://github.com/wuwentao/midea_ac_lan/pull/1167) by [@wuwentao](https://github.com/wuwentao) ([d0875ac](https://github.com/wuwentao/midea_ac_lan/commit/d0875acfaafc9ec83df6c89df69fc55da5d7ae28))
- Add AI-agent issue/PR submission rules [#1199](https://github.com/wuwentao/midea_ac_lan/pull/1199) by [@wuwentao](https://github.com/wuwentao) ([6b29443](https://github.com/wuwentao/midea_ac_lan/commit/6b29443b39a943b71355cf917d23bdc22fc0a1f7))
- Require full URLs for cross-repo issue/PR refs [#1206](https://github.com/wuwentao/midea_ac_lan/pull/1206) by [@wuwentao](https://github.com/wuwentao) ([232aac1](https://github.com/wuwentao/midea_ac_lan/commit/232aac1eae436e67d96039f80d25062c3c8b6ced))
- Add Traditional Chinese (Taiwan) README [#1223](https://github.com/wuwentao/midea_ac_lan/pull/1223) by [@monarchsofchaos004-gif](https://github.com/monarchsofchaos004-gif) ([14688ca](https://github.com/wuwentao/midea_ac_lan/commit/14688ca467660c2d9b7a2f3d13aab6c78eeb092d))
- Improve README navigation, installation, and sponsorship [#1225](https://github.com/wuwentao/midea_ac_lan/pull/1225) by [@wuwentao](https://github.com/wuwentao) ([8fd12bc](https://github.com/wuwentao/midea_ac_lan/commit/8fd12bcc38a0152aaf9ef655e8243854da15a4a3))
- Require complete translations and coverage [#1235](https://github.com/wuwentao/midea_ac_lan/pull/1235) by [@wuwentao](https://github.com/wuwentao) ([0511811](https://github.com/wuwentao/midea_ac_lan/commit/0511811b61c3723c563357b2b548d75c200067b8))
- **c3:** Document firmware query limitations [#1228](https://github.com/wuwentao/midea_ac_lan/pull/1228) by [@wuwentao](https://github.com/wuwentao) ([a1a225c](https://github.com/wuwentao/midea_ac_lan/commit/a1a225c0b6f2f9856fa431767beb724860200074))
- **agents:** Keep uv.lock on the canonical PyPI index [#1236](https://github.com/wuwentao/midea_ac_lan/pull/1236) by [@wuwentao](https://github.com/wuwentao) ([9a05f5e](https://github.com/wuwentao/midea_ac_lan/commit/9a05f5ed21ed61bac2ecbe26ca1ee49b63b8cc67))

### Testing
- Add Home Assistant pytest foundation [#1172](https://github.com/wuwentao/midea_ac_lan/pull/1172) by [@wuwentao](https://github.com/wuwentao) ([7854653](https://github.com/wuwentao/midea_ac_lan/commit/7854653e84334a4e3d1c7200945315924fc17ece))
- Cover the shared Midea entity base [#1174](https://github.com/wuwentao/midea_ac_lan/pull/1174) by [@wuwentao](https://github.com/wuwentao) ([e643a1a](https://github.com/wuwentao/midea_ac_lan/commit/e643a1aad382221ffb462a5416868457feda0cdb))
- Cover binary sensor entities [#1175](https://github.com/wuwentao/midea_ac_lan/pull/1175) by [@wuwentao](https://github.com/wuwentao) ([3547af2](https://github.com/wuwentao/midea_ac_lan/commit/3547af2db70aac17e03e69fa8ddcea1f5e544635))
- Complete button entity coverage [#1176](https://github.com/wuwentao/midea_ac_lan/pull/1176) by [@wuwentao](https://github.com/wuwentao) ([c8c447a](https://github.com/wuwentao/midea_ac_lan/commit/c8c447a15530979eac270abd8a2926c028033442))
- Cover lock entities [#1177](https://github.com/wuwentao/midea_ac_lan/pull/1177) by [@wuwentao](https://github.com/wuwentao) ([5c5ad06](https://github.com/wuwentao/midea_ac_lan/commit/5c5ad06bb328552805eed85efbd74a3b0cf24217))
- Cover number entities [#1178](https://github.com/wuwentao/midea_ac_lan/pull/1178) by [@wuwentao](https://github.com/wuwentao) ([c61a8be](https://github.com/wuwentao/midea_ac_lan/commit/c61a8be2731f6cbb42ed4e6f50b32ef7e1effec8))
- Cover select entities [#1179](https://github.com/wuwentao/midea_ac_lan/pull/1179) by [@wuwentao](https://github.com/wuwentao) ([0899c6b](https://github.com/wuwentao/midea_ac_lan/commit/0899c6b3a3bbec6064ccae11f03b6de1597a9a7f))
- Cover switch entities [#1180](https://github.com/wuwentao/midea_ac_lan/pull/1180) by [@wuwentao](https://github.com/wuwentao) ([29b72f4](https://github.com/wuwentao/midea_ac_lan/commit/29b72f4b36687f6707ab641f2a86795e272f94f8))
- Exercise simple platforms through Home Assistant [#1182](https://github.com/wuwentao/midea_ac_lan/pull/1182) by [@wuwentao](https://github.com/wuwentao) ([17447a5](https://github.com/wuwentao/midea_ac_lan/commit/17447a58e318220cb087d8e271cf30be18a5b7a9))
- Cover device support constants [#1183](https://github.com/wuwentao/midea_ac_lan/pull/1183) by [@wuwentao](https://github.com/wuwentao) ([5f5dc7d](https://github.com/wuwentao/midea_ac_lan/commit/5f5dc7dd204d6585a0394bd6611ea2359138c2a0))
- Cover diagnostics redaction [#1184](https://github.com/wuwentao/midea_ac_lan/pull/1184) by [@wuwentao](https://github.com/wuwentao) ([39ab20f](https://github.com/wuwentao/midea_ac_lan/commit/39ab20ff043219843fcf48d9392e3eb7efbb5c4e))
- Cover config flow [#1190](https://github.com/wuwentao/midea_ac_lan/pull/1190) by [@wuwentao](https://github.com/wuwentao) ([bde0113](https://github.com/wuwentao/midea_ac_lan/commit/bde01134fbf918f0bc97d25d3d0a707e5d3dbbcc))
- Cover fan platform [#1191](https://github.com/wuwentao/midea_ac_lan/pull/1191) by [@wuwentao](https://github.com/wuwentao) ([ac481ea](https://github.com/wuwentao/midea_ac_lan/commit/ac481eaa6781287be7bdcdc3fcf9807b3172aa55))
- Cover humidifier platform [#1193](https://github.com/wuwentao/midea_ac_lan/pull/1193) by [@wuwentao](https://github.com/wuwentao) ([6c381cd](https://github.com/wuwentao/midea_ac_lan/commit/6c381cd97aa03d71343702f25bed0d893e594308))
- Cover light platform [#1194](https://github.com/wuwentao/midea_ac_lan/pull/1194) by [@wuwentao](https://github.com/wuwentao) ([b85ae97](https://github.com/wuwentao/midea_ac_lan/commit/b85ae97446fa54313544da17c3f5fa105a19b4fe))
- Cover sensor platform [#1195](https://github.com/wuwentao/midea_ac_lan/pull/1195) by [@wuwentao](https://github.com/wuwentao) ([18f185f](https://github.com/wuwentao/midea_ac_lan/commit/18f185f02573aff9f70a3f37d3dcdde8b4fc1fda))
- Cover water heater platform [#1196](https://github.com/wuwentao/midea_ac_lan/pull/1196) by [@wuwentao](https://github.com/wuwentao) ([9fce030](https://github.com/wuwentao/midea_ac_lan/commit/9fce0302aa1a455c96a0506eef45a0e36eb285de))
- Cover climate platform [#1197](https://github.com/wuwentao/midea_ac_lan/pull/1197) by [@wuwentao](https://github.com/wuwentao) ([a03e876](https://github.com/wuwentao/midea_ac_lan/commit/a03e8761fe31daff17a4c8648a88ed56e0ac7ed0))
- Cover HA version compatibility branches [#1198](https://github.com/wuwentao/midea_ac_lan/pull/1198) by [@wuwentao](https://github.com/wuwentao) ([92a660e](https://github.com/wuwentao/midea_ac_lan/commit/92a660e41141bcdb4fa5f74608fc56c5390d06f6))
- Enforce 100% coverage [#1200](https://github.com/wuwentao/midea_ac_lan/pull/1200) by [@wuwentao](https://github.com/wuwentao) ([a2402f1](https://github.com/wuwentao/midea_ac_lan/commit/a2402f1211383549948fa71ae22d4f30fe28276d))
## [2026.10.0](https://github.com/wuwentao/midea_ac_lan/compare/v2026.9.2...v2026.10.0) (2026-10-23)

### Features
- **e3:** Add optional cloud water and gas usage statistics sensors [#1078](https://github.com/wuwentao/midea_ac_lan/pull/1078) by [@skyel1u](https://github.com/skyel1u) ([13aba76](https://github.com/wuwentao/midea_ac_lan/commit/13aba7695b4273388a5aee2876550dcee40f5687))
- **e1:** Full dishwasher controls: program, delayed start, pause, door auto-open [#1108](https://github.com/wuwentao/midea_ac_lan/pull/1108) by [@marcoschicote](https://github.com/marcoschicote) ([0175318](https://github.com/wuwentao/midea_ac_lan/commit/0175318090f1679a3636ff31d617f9934fc5e5c8))
- **config_flow:** Hint when a device SN is encrypted on the LAN [#1132](https://github.com/wuwentao/midea_ac_lan/pull/1132) by [@wuwentao](https://github.com/wuwentao) ([bd7fd13](https://github.com/wuwentao/midea_ac_lan/commit/bd7fd131110b0e18951fa894d80078259c215e7a))
- **e1:** Per-model dishwasher estimates, add model 76000228 [#1120](https://github.com/wuwentao/midea_ac_lan/pull/1120) by [@marcoschicote](https://github.com/marcoschicote) ([289d322](https://github.com/wuwentao/midea_ac_lan/commit/289d3221be265c46981ceb751d4496179d4367d7))
- **config:** Persist cloud identity sn8, manufacturer_code, cloud_name [#1105](https://github.com/wuwentao/midea_ac_lan/pull/1105) by [@wuwentao](https://github.com/wuwentao) ([96cce7a](https://github.com/wuwentao/midea_ac_lan/commit/96cce7ae562367715155fc38710795fe7ba5937d))
- **e1:** Readable program and status names, per-model labels [#1121](https://github.com/wuwentao/midea_ac_lan/pull/1121) by [@marcoschicote](https://github.com/marcoschicote) ([5cb7895](https://github.com/wuwentao/midea_ac_lan/commit/5cb7895131885a1d1a1263d7a31fb5463e952998))
- **d9:** Add washer dryer combo device support [#1086](https://github.com/wuwentao/midea_ac_lan/pull/1086) by [@wuwentao](https://github.com/wuwentao) ([6e69432](https://github.com/wuwentao/midea_ac_lan/commit/6e69432f0f7f060dc795fdb6ebd6d2e2ee5933f1))
- **9c:** Add 0x9C integrated kitchen appliance support [#1095](https://github.com/wuwentao/midea_ac_lan/pull/1095) by [@wuwentao](https://github.com/wuwentao) ([18b48bc](https://github.com/wuwentao/midea_ac_lan/commit/18b48bc0eecfd87fcc907bc3f053eb0a5112136e))
- **ed:** Add current quantity preset select and purifier status entities [#1110](https://github.com/wuwentao/midea_ac_lan/pull/1110) by [@jazzzzmaybe](https://github.com/jazzzzmaybe) ([1d4b67e](https://github.com/wuwentao/midea_ac_lan/commit/1d4b67e22e5f88875beeda2cc99565d9d0a5046c))
- **9b:** Add Microwave Steam Convection Oven device support [#1096](https://github.com/wuwentao/midea_ac_lan/pull/1096) by [@wuwentao](https://github.com/wuwentao) ([e7575de](https://github.com/wuwentao/midea_ac_lan/commit/e7575deba5204d951ab9f966f221c83b7c02c2ba))
- **db:** Expose washer controls and completion reservations [#1106](https://github.com/wuwentao/midea_ac_lan/pull/1106) by [@cloverstd](https://github.com/cloverstd) ([e8050c7](https://github.com/wuwentao/midea_ac_lan/commit/e8050c7ded2c13fb5e13a84b0949ca35e4e4cdfa))
- **dc:** Expose dryer controls and completion reservations [#1114](https://github.com/wuwentao/midea_ac_lan/pull/1114) by [@cloverstd](https://github.com/cloverstd) ([658016c](https://github.com/wuwentao/midea_ac_lan/commit/658016c13a2e76e4dba8f320d7124427eba95199))

### Bug Fixes
- **deps:** Bump anyio 4.14.1 to 4.15.1 in uv.lock [#1082](https://github.com/wuwentao/midea_ac_lan/pull/1082) by [@wuwentao](https://github.com/wuwentao) ([ef5ecbf](https://github.com/wuwentao/midea_ac_lan/commit/ef5ecbf6f4d73fe608a602015541ef87d14d518d))
- **deps:** Bump pip 26.1.2 to 26.2.1 in uv.lock [#1083](https://github.com/wuwentao/midea_ac_lan/pull/1083) by [@wuwentao](https://github.com/wuwentao) ([5fcaa11](https://github.com/wuwentao/midea_ac_lan/commit/5fcaa11f55d87128349f1929f73ecc034005354f))
- **i18n:** Normalize wind angle state keys to underscores [#1089](https://github.com/wuwentao/midea_ac_lan/pull/1089) by [@wuwentao](https://github.com/wuwentao) ([221a386](https://github.com/wuwentao/midea_ac_lan/commit/221a386e8e95277bb1a09b50093d8dee661a77a0))
- **deps:** Bump multidict 6.7.1 to 6.9.1 [#1097](https://github.com/wuwentao/midea_ac_lan/pull/1097) by [@wuwentao](https://github.com/wuwentao) ([07c5147](https://github.com/wuwentao/midea_ac_lan/commit/07c51478ef1986d6863f063798a13517ecb75ee2))
- **deps:** Bump urllib3 2.7.0 to 2.8.0 [#1099](https://github.com/wuwentao/midea_ac_lan/pull/1099) by [@wuwentao](https://github.com/wuwentao) ([cd5aa5c](https://github.com/wuwentao/midea_ac_lan/commit/cd5aa5c7f5efa33b99a01d9826cc682aeb96d38c))
- **deps:** Bump virtualenv 21.5.1 to 21.14.5 [#1098](https://github.com/wuwentao/midea_ac_lan/pull/1098) by [@wuwentao](https://github.com/wuwentao) ([1a3e662](https://github.com/wuwentao/midea_ac_lan/commit/1a3e662c733bc2eddfdb543f17fb6b8972eac1ed))
- Close device connections on Home Assistant stop [#1101](https://github.com/wuwentao/midea_ac_lan/pull/1101) by [@anilkusaksiz](https://github.com/anilkusaksiz) ([1f506bb](https://github.com/wuwentao/midea_ac_lan/commit/1f506bbb5da5c23d40e3acd75a60cb1387ea04cc))
- **e1:** Count dishwasher estimates with the lowercase states [#1119](https://github.com/wuwentao/midea_ac_lan/pull/1119) by [@marcoschicote](https://github.com/marcoschicote) ([d2cb2a5](https://github.com/wuwentao/midea_ac_lan/commit/d2cb2a5adf543c0a01d0f76a1558ebf8c7d58e52))
- **fan:** Add BGF10000 preset labels via midea-lan [#1129](https://github.com/wuwentao/midea_ac_lan/pull/1129) by [@lc5900](https://github.com/lc5900) ([714dc41](https://github.com/wuwentao/midea_ac_lan/commit/714dc417222fea6d6fb34478a964522c1c87ce8e))
- **ca:** Derive 310A2111 flex-zone presets [#1094](https://github.com/wuwentao/midea_ac_lan/pull/1094) by [@yezhiming1](https://github.com/yezhiming1) ([03c1b3d](https://github.com/wuwentao/midea_ac_lan/commit/03c1b3de2185a653cf1acdd3bdea351410b9a6a9))

### Documentation
- Add HA integration new-device guide (en/zh-Hans) [#1090](https://github.com/wuwentao/midea_ac_lan/pull/1090) by [@wuwentao](https://github.com/wuwentao) ([2d58275](https://github.com/wuwentao/midea_ac_lan/commit/2d58275136f2bbd31c9567d36dc0dc7c2e9c2649))

### Miscellaneous Tasks
- Add CodeRabbit configuration [#1088](https://github.com/wuwentao/midea_ac_lan/pull/1088) by [@wuwentao](https://github.com/wuwentao) ([5615348](https://github.com/wuwentao/midea_ac_lan/commit/56153480c663685d42002ee8bb424c2c7dcb8246))
- Add funding links [#1109](https://github.com/wuwentao/midea_ac_lan/pull/1109) by [@wuwentao](https://github.com/wuwentao) ([afbdf66](https://github.com/wuwentao/midea_ac_lan/commit/afbdf66c38cee3b2c91e5769b6c2b4651d6d5349))
## [2026.9.2](https://github.com/wuwentao/midea_ac_lan/compare/v2026.9.1...v2026.9.2) (2026-09-28)

### Features
- Replace release-please with manual release workflow [#1050](https://github.com/wuwentao/midea_ac_lan/pull/1050) by [@wuwentao](https://github.com/wuwentao) ([4eccd95](https://github.com/wuwentao/midea_ac_lan/commit/4eccd95c47c0726c54b7553b834f147e1424df7d))
- **e2:** Expose top temperature sensor [#1058](https://github.com/wuwentao/midea_ac_lan/pull/1058) by [@yurkiv](https://github.com/yurkiv) ([2988f59](https://github.com/wuwentao/midea_ac_lan/commit/2988f5902a5998366ece614face69c7113507c36))
- **b8:** Add robot vacuum support [#1065](https://github.com/wuwentao/midea_ac_lan/pull/1065) by [@wuwentao](https://github.com/wuwentao) ([1814404](https://github.com/wuwentao/midea_ac_lan/commit/181440424f8a730b30e8ea1313e96b8a233487da))
- **b1:** Add oven mode and target temperature sensors [#1057](https://github.com/wuwentao/midea_ac_lan/pull/1057) by [@ZeuSJke](https://github.com/ZeuSJke) ([b20202b](https://github.com/wuwentao/midea_ac_lan/commit/b20202bdb52d3d0ee72b55ed7fda3d222c98c4c9))
- **ac:** Expose degerming as a switch [#1063](https://github.com/wuwentao/midea_ac_lan/pull/1063) by [@jazzzzmaybe](https://github.com/jazzzzmaybe) ([1b58507](https://github.com/wuwentao/midea_ac_lan/commit/1b585076c04b266d5db61863732ed355f4cefe8c))
- **fa:** Expose new fan attributes as entities [#1071](https://github.com/wuwentao/midea_ac_lan/pull/1071) by [@wuwentao](https://github.com/wuwentao) ([9c5b9c4](https://github.com/wuwentao/midea_ac_lan/commit/9c5b9c459117d61af354b2a0d116be9e9ed7a701))
- **c3:** Expand C3 heat pump sensor coverage and align with midea-lan v2026.9.2 [#1011](https://github.com/wuwentao/midea_ac_lan/pull/1011) by [@vasicekmilan90-eng](https://github.com/vasicekmilan90-eng) ([120c311](https://github.com/wuwentao/midea_ac_lan/commit/120c31192355fbeded465489b50e16901b32328e))
- **c1:** Add Electric Wall-hung Boiler (0xC1) support [#1072](https://github.com/wuwentao/midea_ac_lan/pull/1072) by [@wuwentao](https://github.com/wuwentao) ([993994c](https://github.com/wuwentao/midea_ac_lan/commit/993994c40f06cce08c640bfaf331131ce8375153))
- **c1:** Add Midea C1 boiler climate entity [#1076](https://github.com/wuwentao/midea_ac_lan/pull/1076) by [@wuwentao](https://github.com/wuwentao) ([e263927](https://github.com/wuwentao/midea_ac_lan/commit/e263927e4e1c4fc4e424f62998c82ab719297409))
- **ed:** Expose FF-body water purifier attributes [#1070](https://github.com/wuwentao/midea_ac_lan/pull/1070) by [@wuwentao](https://github.com/wuwentao) ([c579aec](https://github.com/wuwentao/midea_ac_lan/commit/c579aec85b87dd411bc26175137ef530e2bd9e5a))

### Bug Fixes
- **ac:** Avoid false energy meter resets [#1059](https://github.com/wuwentao/midea_ac_lan/pull/1059) by [@wuwentao](https://github.com/wuwentao) ([5e99eac](https://github.com/wuwentao/midea_ac_lan/commit/5e99eac8e96321357b003fbaed219d65c1aae33e))
- **fc:** Sync underscore value translations [#1068](https://github.com/wuwentao/midea_ac_lan/pull/1068) by [@wuwentao](https://github.com/wuwentao) ([c3b4690](https://github.com/wuwentao/midea_ac_lan/commit/c3b4690351af59b43eca9e47bfedf79cc2c68ad0))
- **x26:** Sync underscore value translations [#1067](https://github.com/wuwentao/midea_ac_lan/pull/1067) by [@wuwentao](https://github.com/wuwentao) ([581fb26](https://github.com/wuwentao/midea_ac_lan/commit/581fb2648a7277920292b75b0bd5ec221e6cc3c4))

### Miscellaneous Tasks
- Remove myself from codeowners [#1052](https://github.com/wuwentao/midea_ac_lan/pull/1052) by [@caibinqing](https://github.com/caibinqing) ([9a62bcc](https://github.com/wuwentao/midea_ac_lan/commit/9a62bcc0684f783ca46200989ab6de547482bf53))
- **i18n:** Translate self_clean entity name to 智清洁 (zh-Hans) [#1061](https://github.com/wuwentao/midea_ac_lan/pull/1061) by [@jazzzzmaybe](https://github.com/jazzzzmaybe) ([07a7dca](https://github.com/wuwentao/midea_ac_lan/commit/07a7dcafa4e7a0a5228698aa3e4647842f5923fe))
# Changelog

## [2026.9.1](https://github.com/wuwentao/midea_ac_lan/compare/v2026.9.0...v2026.9.1) (2026-09-09)


### Bug Fixes

* **ac:** sync climate.py with lib capabilities array format ([#1039](https://github.com/wuwentao/midea_ac_lan/issues/1039)) by [@wuwentao](https://github.com/wuwentao) ([2b7b291](https://github.com/wuwentao/midea_ac_lan/commit/2b7b291f44cad7e74e436ccbe151ac55ff2101bd))
* **config-flow:** explain token account limitations ([#1048](https://github.com/wuwentao/midea_ac_lan/issues/1048)) by [@wuwentao](https://github.com/wuwentao) ([db5b65f](https://github.com/wuwentao/midea_ac_lan/commit/db5b65f8c20ad5bccc5e623267a6dd5cee9a69a3))

## [2026.9.0](https://github.com/wuwentao/midea_ac_lan/compare/v2026.8.0...v2026.9.0) (2026-09-03)


### Features

* **ac:** allow customizing fan_modes via JSON overrides ([#1020](https://github.com/wuwentao/midea_ac_lan/issues/1020)) by [@Hider-alt](https://github.com/Hider-alt) ([0497823](https://github.com/wuwentao/midea_ac_lan/commit/0497823e6c8a3c3d7e7ecee47f6bd1d70bf2b456))
* **ac:** support iECO query and set ([#1023](https://github.com/wuwentao/midea_ac_lan/issues/1023)) by [@wuwentao](https://github.com/wuwentao) ([f012aa1](https://github.com/wuwentao/midea_ac_lan/commit/f012aa1529a79e2eb038393697b9398fd581df3b))
* **bf:** expose full entity set and add sensor timer support ([#909](https://github.com/wuwentao/midea_ac_lan/issues/909)) by [@billhu1996](https://github.com/billhu1996) ([ad27a5e](https://github.com/wuwentao/midea_ac_lan/commit/ad27a5efc923975e990f6e5b3fe1a9d95c16973e))
* **c3:** expose outdoor-unit telemetry sensors for the heat pump ([#1019](https://github.com/wuwentao/midea_ac_lan/issues/1019)) by [@kmich](https://github.com/kmich) ([007bf9d](https://github.com/wuwentao/midea_ac_lan/commit/007bf9de3ee1203831d93af5d14db24c7af88dd2))
* **cd:** expose extended water heater controls ([#1017](https://github.com/wuwentao/midea_ac_lan/issues/1017)) by [@FrancYescO](https://github.com/FrancYescO) ([c351304](https://github.com/wuwentao/midea_ac_lan/commit/c35130426bec0f790ad115c4915f26546d4dc836))
* **ed:** support subtype 395 tea bar appliances ([#995](https://github.com/wuwentao/midea_ac_lan/issues/995)) by [@xiaopan007](https://github.com/xiaopan007) ([a9db7e3](https://github.com/wuwentao/midea_ac_lan/commit/a9db7e323338a7f049dd493ed26dc953c94b7706))

## [2026.8.0](https://github.com/wuwentao/midea_ac_lan/compare/v0.7.1...v2026.8.0) (2026-08-12)


### ⚠ BREAKING CHANGES

* replace midea-local with midea-lan ([#990](https://github.com/wuwentao/midea_ac_lan/issues/990))

### Features

* **ac:** add icons for silent and full mode ([#962](https://github.com/wuwentao/midea_ac_lan/issues/962)) by [@felixschndr](https://github.com/felixschndr) ([7e9bb2e](https://github.com/wuwentao/midea_ac_lan/commit/7e9bb2e3e900a19e48107dd42778ae6afbfef4b0))
* **b0:** expose child_lock, mode and fire_power entities ([#967](https://github.com/wuwentao/midea_ac_lan/issues/967)) by [@kreynolds](https://github.com/kreynolds) ([dc2d318](https://github.com/wuwentao/midea_ac_lan/commit/dc2d318f9c87c137c206fe37f7870424e31d522a))
* replace midea-local with midea-lan ([#990](https://github.com/wuwentao/midea_ac_lan/issues/990)) by [@wuwentao](https://github.com/wuwentao) ([ba4ad15](https://github.com/wuwentao/midea_ac_lan/commit/ba4ad1572be8071f7c2e0a535b3455011633bc5f))
* **water_heater:** advertise ON_OFF for E3/E6/C3 ([#930](https://github.com/wuwentao/midea_ac_lan/issues/930)) by [@wuwentao](https://github.com/wuwentao) ([94e18ac](https://github.com/wuwentao/midea_ac_lan/commit/94e18acd8c6b1f71fe010f04672b1a9151d40a22))


### Bug Fixes

* avoid deprecated CONCENTRATION_* constants on HA &gt;= 2026.7 ([#977](https://github.com/wuwentao/midea_ac_lan/issues/977)) by [@proscar87](https://github.com/proscar87) ([ed760ee](https://github.com/wuwentao/midea_ac_lan/commit/ed760ee34675d873acfde3786830f6293c3b634a))
* **climate:** bounds-check device mode before indexing hvac list ([#919](https://github.com/wuwentao/midea_ac_lan/issues/919)) by [@wuwentao](https://github.com/wuwentao) ([e982c8c](https://github.com/wuwentao/midea_ac_lan/commit/e982c8cdb3ee28896ed206c586eb849aa2588186))
* **config_flow:** avoid duplicate auth and blocking io ([#964](https://github.com/wuwentao/midea_ac_lan/issues/964)) by [@wuwentao](https://github.com/wuwentao) ([0b9db57](https://github.com/wuwentao/midea_ac_lan/commit/0b9db57355472e55b7c22d9a4ccf314d9a5a43cd))
* **config_flow:** run blocking socket I/O in executor jobs ([#915](https://github.com/wuwentao/midea_ac_lan/issues/915)) by [@wuwentao](https://github.com/wuwentao) ([3e1e101](https://github.com/wuwentao/midea_ac_lan/commit/3e1e1010876cccc0fffbb9180e56da7cd1d731a7))
* **config_flow:** stop mutating options list while iterating it ([#916](https://github.com/wuwentao/midea_ac_lan/issues/916)) by [@wuwentao](https://github.com/wuwentao) ([8dde3da](https://github.com/wuwentao/midea_ac_lan/commit/8dde3da4175eab8b4d0b6286a499245cd61242cb))
* **da:** correct wash_level label duplicated as "Rinse count" ([#913](https://github.com/wuwentao/midea_ac_lan/issues/913)) by [@wuwentao](https://github.com/wuwentao) ([97e6da3](https://github.com/wuwentao/midea_ac_lan/commit/97e6da3ce168a41ffbbe7198d0ab98b7d07479bf))
* **entity:** avoid doubled device name in the fallback entity name ([#927](https://github.com/wuwentao/midea_ac_lan/issues/927)) by [@wuwentao](https://github.com/wuwentao) ([a8d9e63](https://github.com/wuwentao/midea_ac_lan/commit/a8d9e631861c614ce91ccc3e0f48a46159ab0067))
* **entity:** route sensor/select/button updates through shutdown guard ([#914](https://github.com/wuwentao/midea_ac_lan/issues/914)) by [@wuwentao](https://github.com/wuwentao) ([4478757](https://github.com/wuwentao/midea_ac_lan/commit/4478757abacc96af42183e7dd62b4ffc7fb29d99))
* **fan:** stop capitalizing preset mode so CE "ECO mode" works ([#912](https://github.com/wuwentao/midea_ac_lan/issues/912)) by [@wuwentao](https://github.com/wuwentao) ([04e3146](https://github.com/wuwentao/midea_ac_lan/commit/04e314619e1dc7f551be96e6a4337faf391c1147))
* **hacs:** raise advertised minimum Home Assistant to 2024.4.1 ([#923](https://github.com/wuwentao/midea_ac_lan/issues/923)) by [@wuwentao](https://github.com/wuwentao) ([1ccc9fe](https://github.com/wuwentao/midea_ac_lan/commit/1ccc9feb7c553da9e67743f8632d2764386b92cc))
* **init:** make options reload robust and unload report real result ([#917](https://github.com/wuwentao/midea_ac_lan/issues/917)) by [@wuwentao](https://github.com/wuwentao) ([dca4e8f](https://github.com/wuwentao/midea_ac_lan/commit/dca4e8f5087753848ddacfd9fdb082efa36d33f2))
* **light:** recompute color modes so dimmable lights are not stuck on/off ([#911](https://github.com/wuwentao/midea_ac_lan/issues/911)) by [@wuwentao](https://github.com/wuwentao) ([ec3c939](https://github.com/wuwentao/midea_ac_lan/commit/ec3c9393700bb4f368fe6028d7d7edf01b2205da))
* **registry:** correct invalid and non-standard entity icons ([#918](https://github.com/wuwentao/midea_ac_lan/issues/918)) by [@wuwentao](https://github.com/wuwentao) ([66fe75e](https://github.com/wuwentao/midea_ac_lan/commit/66fe75e3f98c3860520dadcbdc9b948d29bc8291))
* **vscode:** sync editor config with pre-commit/CI ([#955](https://github.com/wuwentao/midea_ac_lan/issues/955)) by [@wuwentao](https://github.com/wuwentao) ([27da176](https://github.com/wuwentao/midea_ac_lan/commit/27da176955a92bd243d1e323328de740692b231e))


### Miscellaneous Chores

* force release 2026.8.0 by [@wuwentao](https://github.com/wuwentao) ([892d618](https://github.com/wuwentao/midea_ac_lan/commit/892d618ffa7fc7b6b8d4876a8828afbb76215f55))

## [0.7.1](https://github.com/wuwentao/midea_ac_lan/compare/v0.7.0...v0.7.1) (2026-07-27)


### Bug Fixes

* **ac:** fan modes collapse to only "full" on stepless/inverter ACs ([#900](https://github.com/wuwentao/midea_ac_lan/issues/900)) by [@felixschndr](https://github.com/felixschndr) ([f92a068](https://github.com/wuwentao/midea_ac_lan/commit/f92a068a4cba30aca0042a24605b325277bc74ff))

## [0.7.0](https://github.com/wuwentao/midea_ac_lan/compare/v0.6.12...v0.7.0) (2026-07-24)


### Features

* **ac:** add group 1, 2 and 7 diagnostic sensors ([#887](https://github.com/wuwentao/midea_ac_lan/issues/887)) by [@s00500](https://github.com/s00500) ([cef2df6](https://github.com/wuwentao/midea_ac_lan/commit/cef2df69f1673e5f74b63e55bc233fe2aa83afb9))
* **ac:** add Power Rate Limit (rate_select / Gen mode) select entity ([#839](https://github.com/wuwentao/midea_ac_lan/issues/839)) by [@vaughnitem](https://github.com/vaughnitem) ([ed59e6d](https://github.com/wuwentao/midea_ac_lan/commit/ed59e6d9b89e8fbed15b6343c7f4591d28f4fc80))
* **ac:** derive climate modes/fan/swing/presets from B5 capabilities ([#862](https://github.com/wuwentao/midea_ac_lan/issues/862)) by [@Pulpyyyy](https://github.com/Pulpyyyy) ([6cc51ab](https://github.com/wuwentao/midea_ac_lan/commit/6cc51abe822fce9b02438134a305bae8588c166c))
* **ac:** expose model-reported diagnostics and airflow ([#883](https://github.com/wuwentao/midea_ac_lan/issues/883)) by [@cold-snap](https://github.com/cold-snap) ([9af2be4](https://github.com/wuwentao/midea_ac_lan/commit/9af2be48f78727462a60b02908f4cf0b563e10de))
* **ac:** use device min/max temperature for climate bounds ([#857](https://github.com/wuwentao/midea_ac_lan/issues/857)) by [@Pulpyyyy](https://github.com/Pulpyyyy) ([5566c67](https://github.com/wuwentao/midea_ac_lan/commit/5566c67be798cd60e18245671cff8af767de0c90))
* add French translations ([#718](https://github.com/wuwentao/midea_ac_lan/issues/718)) by [@Pulpyyyy](https://github.com/Pulpyyyy) ([0b8fa8f](https://github.com/wuwentao/midea_ac_lan/commit/0b8fa8f2ad86ec2be1047c5ecda61c530abf9357))
* add MAC address/SN to device_info in midea_entity.py ([#868](https://github.com/wuwentao/midea_ac_lan/issues/868)) by [@zeehio](https://github.com/zeehio) ([cb0d4f3](https://github.com/wuwentao/midea_ac_lan/commit/cb0d4f3789f5c505baf7fb5bea7b8527780fdd32))
* **e1:** add mode select and usage estimates ([#826](https://github.com/wuwentao/midea_ac_lan/issues/826)) by [@riccihenrique](https://github.com/riccihenrique) ([57a4875](https://github.com/wuwentao/midea_ac_lan/commit/57a4875b6d267bd47fa25a6ebd8762fd5e30f3ed))
* **e2:** add memory (Memo U) and sterilization switches ([#849](https://github.com/wuwentao/midea_ac_lan/issues/849)) by [@Pulpyyyy](https://github.com/Pulpyyyy) ([d1c09e3](https://github.com/wuwentao/midea_ac_lan/commit/d1c09e3f260d081a2ffe01824dd6ae3380661249))
* **ed:** support 0xED soft water machine new attrs ([#884](https://github.com/wuwentao/midea_ac_lan/issues/884)) by [@billhu1996](https://github.com/billhu1996) ([0d65c02](https://github.com/wuwentao/midea_ac_lan/commit/0d65c02416e4725c4170d75253dd70a293af8864))


### Bug Fixes

* **entity:** guard update_state against closed event loop on shutdown ([#874](https://github.com/wuwentao/midea_ac_lan/issues/874)) by [@Pulpyyyy](https://github.com/Pulpyyyy) ([f5222c1](https://github.com/wuwentao/midea_ac_lan/commit/f5222c1df10eb46f47d26cd17a5ee267fbc26ff6))
* **entity:** subscribe to device updates in async_added_to_hass ([#869](https://github.com/wuwentao/midea_ac_lan/issues/869)) by [@Pulpyyyy](https://github.com/Pulpyyyy) ([d7f588a](https://github.com/wuwentao/midea_ac_lan/commit/d7f588aeb028efe975006ed2e0d8c88c310ff9dd))
* **i18n:** sync all locale translations with en.json base ([#889](https://github.com/wuwentao/midea_ac_lan/issues/889)) by [@wuwentao](https://github.com/wuwentao) ([f312454](https://github.com/wuwentao/midea_ac_lan/commit/f312454f13dc07a0088fb35c20e645bd5b82b2e7))
* **migration:** honor IP override and guard discovery in mac/sn backfill ([#890](https://github.com/wuwentao/midea_ac_lan/issues/890)) by [@wuwentao](https://github.com/wuwentao) ([6c00213](https://github.com/wuwentao/midea_ac_lan/commit/6c00213db2a13f38e23c546b00f0d74d53e57c90))
* set entity_id with correct domain ([#855](https://github.com/wuwentao/midea_ac_lan/issues/855)) by [@caibinqing](https://github.com/caibinqing) ([0519e4a](https://github.com/wuwentao/midea_ac_lan/commit/0519e4a387809c25e85747b90d07c740de167170))
