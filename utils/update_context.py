def update_context(context_file, business_context):
    marker = "<!-- CUSTOM_CONTEXT -->"

    default_context = context_file.read_text().split(marker)[0]

    full_context = default_context + marker + "\n" + business_context

    context_file.write_text(full_context, encoding="utf-8")

    print("Business context updated successfully.")