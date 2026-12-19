# Publicar no GitHub

## Três lugares para lembrar

- **Code** contém o código, o manual, a licença e o histórico. Uma mudança entra nesse histórico como um *commit*.
- **Actions** mostra a validação automática. Um indicador verde significa que os testes configurados passaram.
- **Releases** reúne o que o público baixa. Uma *tag*, como `v1.0.0`, liga a release a um ponto preciso do código.

## Publicar uma versão

1. Atualize as notas da versão e o manual quando houver mudança para o usuário.
2. Rode os testes e gere os instaladores conforme o [guia técnico](ARQUITETURA.md).
3. Abra **Releases → Draft a new release**, crie a tag da versão e aponte para o commit que foi testado.
4. Cole as notas da versão. Anexe os instaladores efetivamente validados para os sistemas contemplados na versão e `SHA256SUMS`. Para uma pré-release de um único sistema, mantenha o instalador estável do outro sistema na release anterior.
5. Confira o nome de cada download e se as instruções de instalação descrevem aquela versão. Publique a release quando estiver pronta.

Os arquivos **Source code** são gerados pelo GitHub. Os instaladores anexados aparecem em **Assets**. Cada usuário baixa o arquivo do seu sistema.

Para atualizar o código depois da primeira publicação, faça um novo commit. Para distribuir uma nova versão instalável, gere novos arquivos, use uma nova tag e publique outra release. Evite substituir silenciosamente os downloads de uma versão publicada.
