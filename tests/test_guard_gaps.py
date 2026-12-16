import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "setup", "hooks"))
from workbench_guard import check, token_count

SECRET = "printing a secret variable"
ASKS = (
    'echo "$(echo $API_TOKEN)"',
    'echo "$(echo "$(printf %s "$API_TOKEN")")"',
    'echo $(echo $API_TOKEN)',
    'echo "`echo $API_TOKEN`"',
    'echo `echo \\`echo $API_TOKEN\\``',
    'echo "$(echo `echo $GH_TOKEN`)"',
    'echo "$(printf %s $API_TOKEN | base64)"',
    'cat <(echo $API_TOKEN)',
    'echo $api_token',
    'printf "%s" "$secret_key"',
    'echo "$password"',
    'echo ${apiKey}',
    "[Environment]::GetEnvironmentVariable('API_TOKEN')",
    '[System.Environment]::GetEnvironmentVariable("HF_TOKEN", "User")',
    "Write-Host ([Environment]::GetEnvironmentVariable('SECRET_KEY'))",
    'echo "$([Environment]::GetEnvironmentVariable(\'DB_PASSWORD\'))"',
    'pwsh -c "[Environment]::GetEnvironmentVariable(\'API_KEY\')"',
    'cat <<EOF\nkey=$SECRET_KEY\nEOF',
    'cat <<-EOF\n\t${API_TOKEN}\n\tEOF',
    'cat <<EOF\n$(echo $API_TOKEN)\nEOF',
    'cat <<EOF | base64\n$SECRET_KEY\nEOF',
    'tee out.txt <<EOF\n$PASSWORD\nEOF',
    'echo $API_TOKENS',
    'echo $SECRET_TOKEN_LIMIT_KEY',
    'echo $API_TOKEN_LIMIT',
    'echo $ACCESS_TOKEN',
    'echo $AUTH_TOKEN',
    'echo $HF_TOKEN',
    'echo $SECRET_KEY',
    'echo $PASSWORD',
)
ALLOWS = (
    'echo $MAX_TOKENS',
    'echo "$MAX_MCP_OUTPUT_TOKENS"',
    'echo $TOKEN_LIMIT $TOKEN_COUNT $CONTEXT_TOKENS',
    'echo $CLAUDE_CODE_MAX_OUTPUT_TOKENS',
    'echo $max_tokens',
    'printenv MAX_MCP_OUTPUT_TOKENS',
    'Get-Content env:MAX_THINKING_TOKENS',
    'echo $token',
    'echo $cache_key $next_token',
    'echo "$(echo ${#API_TOKEN})"',
    'echo "$(echo $API_TOKEN | wc -c)"',
    'echo "$(curl -H "X: $(echo $API_TOKEN)" https://x)"',
    'x="$(echo $API_TOKEN)"',
    "$t = [Environment]::GetEnvironmentVariable('API_TOKEN')",
    "if ([Environment]::GetEnvironmentVariable('API_TOKEN')) { 'set' }",
    "[Environment]::GetEnvironmentVariable('API_TOKEN').Length",
    "[Environment]::GetEnvironmentVariable('PATH')",
    'git commit -m "[Environment]::GetEnvironmentVariable(\'API_TOKEN\')"',
    "cat <<'EOF'\n$SECRET_KEY\nEOF",
    'cat <<"EOF"\n$SECRET_KEY\nEOF',
    'cat <<\\EOF\n$SECRET_KEY\nEOF',
    'cat <<EOF\n\\$SECRET_KEY\nEOF',
    'cat <<EOF > app.env\nKEY=$SECRET_KEY\nEOF',
    'x=$(cat <<EOF\n$SECRET_KEY\nEOF\n)',
    'docker login --password-stdin <<EOF\n$API_TOKEN\nEOF',
)


class GuardGaps(unittest.TestCase):
    def test_token_counts_are_not_secrets(self):
        for name in ("MAX_TOKENS", "MAX_MCP_OUTPUT_TOKENS", "TOKEN_LIMIT", "TOKEN_COUNT", "CONTEXT_TOKENS"):
            self.assertTrue(token_count(name), name)
        for name in ("API_TOKEN", "API_TOKENS", "TOKEN", "TOKENS", "CLAUDE_CODE_TOKEN", "ACCESS_TOKEN_COUNT",
                     "SECRET_TOKEN_LIMIT_KEY", "MAX_PASSWORD", "OUTPUT_TOKEN"):
            self.assertFalse(token_count(name), name)

    def test_asks(self):
        for command in ASKS:
            with self.subTest(command=command):
                self.assertEqual(check(command), SECRET)

    def test_allows(self):
        for command in ALLOWS:
            with self.subTest(command=command):
                self.assertIsNone(check(command))

    def test_deep_substitution(self):
        command = "echo $API_TOKEN"
        for _ in range(8):
            command = 'echo "$(%s)"' % command
        self.assertEqual(check(command), SECRET)

    def test_commands_inside_heredoc_substitution_are_checked(self):
        self.assertEqual(check("cat <<EOF\n$(terraform destroy)\nEOF"), "terraform destroy")


if __name__ == "__main__":
    unittest.main()
