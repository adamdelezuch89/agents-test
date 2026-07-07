import { tool } from "@opencode-ai/plugin"

// Stub — stała odpowiedź, żeby trace był porównywalny między frameworkami (jak case/scenario.py).
export default tool({
  description: "Zwraca aktualną pogodę dla podanego miasta.",
  args: { city: tool.schema.string().describe("Nazwa miasta") },
  async execute(args) {
    return JSON.stringify({ city: args.city, temp_c: 3, condition: "snow" })
  },
})
