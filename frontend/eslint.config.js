import ts from "typescript-eslint";
export default [...ts.configs.recommended, { ignores: ["src/schema.d.ts"] }];
