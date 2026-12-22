# 参与 Home Butler

感谢帮忙复现问题、改进文档和扩展设备适配。项目采用[非商业许可](LICENSE)，商业使用另行授权。请先了解[适用范围](COMMERCIAL.md)。

## 提交前

1. 只用虚拟家庭或完全合成的数据复现。记录系统、Python 版本、最短复现步骤、预期和实际结果。不要提交住址、设备号、户型、登录信息、原始日志或凭据。
2. 核实你有权提交代码及素材，注明来源和第三方条款。不复制厂商受限组件、非公开接口实现或来历不明的素材。安全问题请看 [SECURITY.md](SECURITY.md)。
3. 在源码根目录依次运行以下命令，说明用例结果及未测试范围。测试只使用虚拟配置、临时目录和本机回环。安装 HA 的路径以模拟验证。
   
```sh
python3 -B benchmarks/standalone/build.py
python3 -B onboarding/build.py
python3 -B -m unittest discover -s tests -p 'onboarding*_test.py'
```

离线 Core 按摘要锁定。若修改了 Core，先核对变更与新摘要，经评审后更新预览构建中的固定值，并重新验证两个系统。

## 贡献授权

你保留自己贡献的权利。请在提交说明中明确确认你有权贡献，并同意按本项目的非商业许可提供本次贡献。未经明确同意的提交不合并。

如果某项贡献还要纳入商业版本，项目方须事先另行取得允许商业使用及相应再许可的书面授权，记录权利人、对应提交和授权范围。普通 PR、反馈或合并操作不代替该授权。未取得相应权利的部分须独立标记并排除在商业交付之外。

Contributors retain their rights. Confirm permission to contribute under the project license. Commercial use or sublicensing of a contribution requires separate written clearance. Use synthetic test data only.
