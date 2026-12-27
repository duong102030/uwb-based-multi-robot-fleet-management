# Markdown Documentation Standards

## Purpose and Scope

Investigate the existing source code and generate comprehensive technical documentation in Markdown (.md) format.

## Documentation Standards

- Use professional technical English.
- Use precise, concise, and unambiguous terminology.
- Avoid conversational language, redundant explanations, and unnecessary descriptions.
- Maintain consistent terminology, capitalization, and formatting.
- Follow a logical heading hierarchy using Markdown.

## Document Structure

Only include sections relevant to the actual implementation.

1. Overview
2. Purpose and Scope
3. System Architecture
4. Prerequisites and Dependencies
5. Technical Specifications
6. Component Design
7. Implementation Details
8. System Workflow
9. Configuration and Usage
10. Error Handling
11. Testing and Validation
12. Troubleshooting
13. Limitations and Known Issues
14. References

## Diagrams and Visualization

- Use Mermaid diagrams where applicable.
- Include system architecture diagrams, flowcharts, sequence diagrams, and state diagrams.
- Clearly illustrate component interactions, data flow, decision points, and error-handling paths.
- Ensure all Mermaid diagrams use valid syntax.

## Formatting Requirements

- Use Markdown tables for technical specifications, configuration parameters, and interface definitions.
- Use fenced code blocks with appropriate language identifiers.
- Provide realistic command-line examples.
- Use relative paths for internal repository references.
- Maintain a consistent document structure throughout the repository.

## Accuracy and Validation

- Analyze the actual implementation before writing documentation.
- Ensure all technical descriptions match the current source code.
- Do not fabricate unsupported functionality, configuration parameters, or implementation details.
- Clearly identify missing information, assumptions, and known limitations.
- Validate Markdown formatting, internal links, and diagram syntax.

## Deliverables

- Keep installation and the first runnable example in [README.md](../README.md).
- Document configuration, interfaces and test procedures in [REFERENCE.md](../REFERENCE.md).
- Keep mathematical models and coordination rules in [algorithm/algorithms.md](../algorithm/algorithms.md).
- Store supporting figures in [docs/](../docs). Check links whenever files move or are removed.
- Update the README navigation when a guide or section changes.
- Do not modify application source code unless explicitly requested.
- Provide a summary of all created and updated documentation files.
