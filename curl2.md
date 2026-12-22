```bash
curl -s -X POST http://localhost:3000/documents/upload/parse \
  -F 'file=@./test-files/申论总结课.pptx' \
  -F 'authorId=10001' \
  -F 'createBy=10001' | jq
```
```bash
curl -s -X POST http://localhost:3000/documents/upload/parse \
  -F 'file=@./test-files/李先生_28岁_76761.pdf' \
  -F 'authorId=10001' \
  -F 'createBy=10001' | jq
curl -s -X POST http://localhost:3000/documents/upload/parse \
  -F 'file=@./test-files/员工考勤表.xlsx' \
  -F 'authorId=10001' \
  -F 'createBy=10001' | jq
curl -s -X POST http://localhost:3000/documents/upload/parse \
  -F 'file=@./test-files/梁多强_Agent开发_17601230573.docx' \
  -F 'authorId=10001' \
  -F 'createBy=10001' | jq
```

```bash
DOC_ID='393677016617979904'
curl -s "http://localhost:3000/documents/${DOC_ID}" | jq
```

python3 clean.py tmp.md

npx prettier --write tmp.md

