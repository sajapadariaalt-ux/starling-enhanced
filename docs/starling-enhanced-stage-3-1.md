# Starling Enhanced — Etapas 3 e 3.1

## Escopo desta entrega

Esta atualização aprimora a ferramenta ARM32 existente e integra o resultado ao contrato de carregamento Android já presente no Starling. Ela **não** implementa uma conversão universal de mods e não afirma compatibilidade sem compilação e teste no dispositivo.

### Etapa 3 — melhorias
- Mantém `starling_modc.py` como entrada para criar, validar, empacotar, verificar e compilar projetos `.smod`.
- Reforça a validação de pacotes ZIP: caminhos duplicados/perigosos, links simbólicos e limites de tamanho descompactado.
- Mantém o backend `tools/android_native_sdk.py`, que compila no mesmo workspace/Cargo build do jogo e aceita `--abi`.
- Mantém o alvo Android ARM32 `armeabi-v7a`, Rust `armv7-linux-androideabi` e NDK `armv7a-linux-androideabi`.
- Após a compilação, verifica os hashes e a arquitetura ELF das bibliotecas.

### Etapa 3.1 — integração com o jogo
O código Android já existente em `crates/sunrise-client/src/android_lib.rs` procura `native-libs/native-mods.json`, abre as bibliotecas e pacotes e deixa de fora os mods cujo conjunto não passa na validação, permitindo que o jogo continue sem eles. O SDK já produz exatamente o layout de saída esperado:
- `native-mods.json`
- `lib<id>.so`
- `sunrise-native-mods/<id>/`

`tools/starling_stage31.py` fornece:
- `audit`: auditoria estática dos alvos ARM32, SDK, runtime, preparação do jogo e downloader.
- `verify OUT`: valida o índice, os arquivos, SHA-256, ABI ELF e diretórios de pacote.
- `stage OUT APP_PRIVATE`: copia atomicamente o pacote verificado para `APP_PRIVATE/native-libs`, o diretório que o runtime já consome. Por segurança, recusa substituir um `native-libs` existente; `--replace` exige decisão explícita e backup prévio.

Exemplo de uso em um ambiente de build Android configurado:

```bash
python3 tools/starling_stage31.py audit
python3 tools/starling_modc.py validate caminho/do/mod
python3 tools/starling_modc.py pack caminho/do/mod --out dist/meu_mod.smod
python3 tools/starling_modc.py check --out target/mod-check dist/meu_mod.smod
python3 tools/starling_modc.py build --profile quick --out target/arm32-mods dist/meu_mod.smod
python3 tools/starling_stage31.py verify target/arm32-mods
# Apenas em ambiente de teste com acesso ao diretório privado do app:
python3 tools/starling_stage31.py stage target/arm32-mods /caminho/para/app-private
```

O `stage` é uma ferramenta de preparação/teste; não é chamado automaticamente pelo instalador de Minecraft, não altera saves/contas/downloads e não substitui permissões Android. O runtime permanece responsável por abrir o diretório privado no início do jogo. Não se deve copiar bibliotecas ARM64 para ARM32.

## Auditoria do instalador e downloads

A preparação do Minecraft existente continua sob `sunrise-client-gameplay/.../setup` e `sunrise-client::preparer`; o download do navegador usa HTTPS, limites e validação de checksum. Esta etapa não altera o fluxo de autenticação, obtenção de arquivos oficiais, runtime Java, versões, mundos, saves, resource packs ou diretório compartilhado: a auditoria não encontrou justificativa segura para substituir esses subsistemas para adicionar mods nativos. A integração é feita no ponto já previsto pelo runtime (`SUNRISE_PRIVATE/native-libs`), sem interceptar nem reimplementar o downloader.

## Bloqueio conhecido antes do teste de carregamento ARM32

O workflow `starling-enhanced-android.yml` ainda mantém o ARM32 no caminho antigo de biblioteca única. O passo `android_native_sdk.py prepare` e o empacotamento dinâmico do jogo/mod API são executados somente para ARM64. Portanto, compilar um `.smod` para `armeabi-v7a` e verificar seu ELF não prova que o APK ARM32 atual consiga resolver as dependências dinâmicas e carregar o mod. O teste de compilação/validação do artefato pode ser feito separadamente; o teste dentro do jogo deve aguardar a integração ARM32 do host/API e seu empacotamento, sem antecipar um APK nesta etapa.

A ferramenta `starling_stage31.py stage` também é uma operação manual de preparação de diretório privado, não uma etapa automática do downloader/instalador. A ligação automática ao fluxo de instalação do app continua pendente e precisa ser implementada/testada no código Android antes de declarar a Etapa 3.1 totalmente concluída.

## Limitações e testes

- `audit` é uma verificação estática de contratos do código-fonte.
- Testes Python direcionados validam CLI, manifesto, caminhos ZIP, proteção contra sobrescrita e verificações de ABI; não equivalem a executar o Minecraft.
- Para compilar mods reais são necessários Android SDK/NDK, Rust target ARM32, o checkout/staging de jogo compatível e os pins exatos do jogo/API.
- O `sunrise-mod.toml` exige `native.sunrise` como commit exato de 40 caracteres; o valor de exemplo do scaffold deve ser substituído.
- Mixins/Horizon podem exigir o fluxo de staging de fonte descrito em `tools/android_native_sdk.py`; o front-end não remove essa exigência.
- Não foi compilado APK e não houve teste em aparelho nesta etapa.

## Fora do escopo
- Shaders: Etapa 4.
- Correções específicas do suporte ARM64: Etapa 5.
- Identidade final e builds APK ARM32/ARM64: Etapa 6.
