#!/bin/bash
# Development quality checks script
# Usage:
#   ./quality.sh          Run all checks
#   ./quality.sh format   Auto-format code with black
#   ./quality.sh check    Check formatting without modifying files
#   ./quality.sh test     Run tests only

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

run_format() {
    echo -e "${YELLOW}Formatting code with black...${NC}"
    uv run black backend/
    echo -e "${GREEN}Formatting complete.${NC}"
}

run_check() {
    echo -e "${YELLOW}Checking code formatting...${NC}"
    if uv run black --check backend/; then
        echo -e "${GREEN}All files are properly formatted.${NC}"
    else
        echo -e "${RED}Some files need formatting. Run './quality.sh format' to fix.${NC}"
        return 1
    fi
}

run_tests() {
    echo -e "${YELLOW}Running tests...${NC}"
    uv run pytest backend/tests/ -v
    echo -e "${GREEN}Tests passed.${NC}"
}

case "${1:-all}" in
    format)
        run_format
        ;;
    check)
        run_check
        ;;
    test)
        run_tests
        ;;
    all)
        run_check
        echo ""
        run_tests
        echo ""
        echo -e "${GREEN}All quality checks passed!${NC}"
        ;;
    *)
        echo "Usage: $0 {format|check|test|all}"
        exit 1
        ;;
esac
