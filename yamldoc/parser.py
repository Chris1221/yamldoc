import re
import yamldoc.entries
from datetime import date


def parse_yaml(file_path, char="#'", debug=False, exclude_char="#'!", override_exclude=False):
    """
    Parse a YAML file and return a list of YAML classes.

    Arguments:
        file_path: Path to the YAML file.
        char: A character string used to identify yamldoc blocks.
        debug: Print debug information
        exclude_char: A character string used to identify blocks to exclude.


    Return:
        List of YAML blocks.
    """

    # The parser works as follows:
    #   YAML files have key value pairings seperated by
    #   newlines. The most straightforward kind of things to parse will be
    #   keyvalue pairs preceeded by comments with the Doxygen marker #'
    #   (or whatever the user specifies). The parser will look for these
    #   comments and then parse the key value pairs that follow. The
    #   parser will then look for the next comment and repeat the
    #   process. The parser will also look for a comment that starts with
    #   the exclude_char and ignore the following block.

    current_entry = None
    meta = ""
    things = []
    sub_stack = []  # [(MetaEntry, indent_level), ...] tracks nested scope within current_entry

    with open(file_path) as yaml:
        for line in [l for l in yaml.readlines() if l.rstrip()]:
            if debug:
                print(line.rstrip())

            if current_entry is not None:
                if current_entry.isBase:
                    # If we're back at 0 indentation, the
                    # block is done and we need to quit.
                    if len(line) - len(line.lstrip(" ")) == 0:
                        # Is current_entry a list or a meta-entry?
                        if current_entry.is_list():
                            if debug:
                                print("@\tAdding list entry to things.")
                            things.append(current_entry.to_list_entry())
                        else:
                            if debug:
                                print("@\tAdding meta entry to things.")
                            things.append(current_entry)
                        current_entry = None
                        sub_stack = []

                    # If not, continue parsing the sub entries.
                    #
                    if current_entry is not None:
                        if line.lstrip(" ").startswith(char) or line.lstrip(
                            " "
                        ).startswith(exclude_char):
                            meta = meta + line.lstrip().rstrip()
                        else:
                            indent = len(line) - len(line.lstrip(" "))

                            # Pop stack frames that are at or deeper than current indent
                            while sub_stack and sub_stack[-1][1] >= indent:
                                sub_stack.pop()

                            # The active target is the innermost in-scope MetaEntry
                            target = sub_stack[-1][0] if sub_stack else current_entry

                            try:
                                key, value = line.lstrip().lstrip("-").lstrip().rstrip().split(":", 1)

                                if not value.lstrip():
                                    new_entry = yamldoc.entries.MetaEntry(
                                        key, meta, char, exclude_char, override_exclude
                                    )
                                    target.entries.append(new_entry)
                                    sub_stack.append((new_entry, indent))
                                else:
                                    new_entry = yamldoc.entries.Entry(
                                        key,
                                        value.lstrip(" "),
                                        meta.lstrip(),
                                        char,
                                        exclude_char,
                                        override_exclude
                                    )
                                    target.entries.append(new_entry)

                                if debug:
                                    print("@\tFound an entry and deposited it in meta.")
                                meta = ""
                            except ValueError:
                                # If there's only one value, it's a list element.
                                if debug:
                                    print("@\tFound a list entry.")

                                if len(target.entries) != 0:
                                    if isinstance(target.entries[-1], yamldoc.entries.MetaEntry):
                                        target.entries[-1].entries.append(
                                            yamldoc.entries.ListElement(
                                                line.lstrip().lstrip("-").lstrip().rstrip()
                                            )
                                        )
                                    else:
                                        target.entries.append(
                                            yamldoc.entries.ListElement(
                                                line.lstrip().lstrip("-").lstrip().rstrip()
                                            )
                                        )
                                else:
                                    target.entries.append(
                                        yamldoc.entries.ListElement(
                                            line.lstrip().lstrip("-").lstrip().rstrip()
                                        )
                                    )

            # Either we haven't started yet
            # or we've just flushed the entry.
            if current_entry is None:
                # Find the number of leading spaces.
                # YAML only uses spaces.
                nspaces = len(line) - len(line.lstrip(" "))
                if debug:
                    print("@\tFound " + str(nspaces) + " indent level.")

                if nspaces == 0:
                    current_entry = None
                    # A leading document marker may have a trailing comment.
                    # Do not skip separators between populated documents.
                    if not things and re.fullmatch(r"---(?:[ \t]+#.*)?", line.rstrip()):
                        continue
                    if line.startswith(char):
                        meta = meta + line.rstrip()
                    elif line.startswith("#"):
                        pass
                    else:
                        key, value = line.rstrip().split(":", 1)

                        # If there is no value, this is the beginning of a
                        # base entry (i.e. there are subentries to follow)
                        #
                        # This could also be a simple list entry but I can't
                        # know that until I see the next line.
                        if not value.lstrip():
                            current_entry = yamldoc.entries.MetaEntry(
                                key, meta, char, exclude_char, override_exclude
                            )

                            # Metadata must be flushed after being added as a parent
                            # element
                            meta = ""

                            if debug:
                                print("@\tFound a meta entry.")
                            continue

                        # Otherwise continue on.
                        else:
                            things.append(
                                yamldoc.entries.Entry(
                                    key,
                                    value.lstrip(" "),
                                    meta.lstrip(),
                                    char,
                                    exclude_char,
                                    override_exclude
                                )
                            )
                            if debug:
                                print("@\tFound an entry.")
                            meta = ""

        # The file might run out
        # before the final meta
        # entry is added.
        try:
            if current_entry is not None:
                if current_entry.isBase:
                    if current_entry.is_list():
                        things.append(current_entry.to_list_entry())
                    else:
                        things.append(current_entry)
        except AttributeError:
            pass

    return things


def key_value(line):
    """
    Extract a key value pair from a single YAML line.

    Arguments:
        line: A character string to be processed.

    Returns:
        Key value pairing; alternatively, if not value i present, just the key.
    """
    try:
        key, value = line.rstrip().lstrip(" ").split(":", 1)
    except ValueError:
        values = line.rstrip().lstrip(" ").split(":", 1)
        key = values[0]
        value = "".join(values[1:])
    if not value:
        return key
    return (key, value.lstrip(" "))


def count_indent(line):
    """
    Count indentation level.

    Arguments:
        line: A character string to be processed.
    """
    return len(line) - len(line.lstrip(" "))


def parse_schema(path_to_file, debug=False):
    """
    Parse a schema file to identify key value pairing of
    values and their associated types.

    Arguments:
        path_to_file: Path to schema file.

    Returns: Tuple of (schema, specials) where specials are unique YAMLDOC strings for
    the title and description of the desired markdown.
    """
    name = "base"

    indent = [0, 0]

    specials = {}
    indents = {}
    current = {}

    extras = {}
    parent = None

    special_type_case = False

    with open(path_to_file) as schema:
        for line in [line for line in schema.readlines() if line.rstrip()]:
            indent = [indent[1], count_indent(line)]

            # The base level has to start with a special name
            # because it is not named in the schema.
            try:
                key, value = key_value(line)
            except ValueError:
                key = key_value(line)
                value = None

            # This is awkwardly placed but we have to deal
            # with a special case where lines
            # start with a dash, and indicate that
            # variables have multiple types.
            #
            # If this has been observed further inside the
            # loop, and the line does indeed start with a dash
            if special_type_case:
                # If the indent has decreased, then
                # the list of types has finished.
                if indent[1] < indent[0]:
                    special_type_case = False
                elif line.lstrip(" ").startswith("-"):
                    value = line.lstrip(" ").lstrip("- ").rstrip()
                    current[parent][name].append(value)  # noqa: F821
                    indents[parent][name].append(indent[1])  # noqa: F821
                    continue
                else:
                    raise TypeError("You must specify a value for type.")

            SPECIAL_KEYS = [
                "$schema",
                "_yamldoc_title",
                "_yamldoc_description",
                "description",
            ]
            if key in SPECIAL_KEYS:
                assert value is not None
                specials[key.replace("$", "")] = value

            # Top level properties option
            if value is None:
                if key == "properties":
                    current[name] = {}
                    indents[name] = {}
                    extras[name] = {}
                    continue

            # Deal with increasing indent levels
            # The actual amount of indent is not
            # relevant (though it may be for
            # parsing a valid YAML document.
            if indent[1] >= indent[0]:
                if value is None:
                    # If the key is properties
                    # then we are starting a new object
                    # definition.
                    if key == "properties":
                        current[name] = {}
                        indents[name] = {}
                        extras[name] = {}
                        continue

                    # This is a special case where
                    # there can be multiple types
                    # given for a particular variable.
                    elif key == "type":
                        current[parent][name] = []  # noqa: F821
                        indents[parent][name] = []  # noqa: F821
                        special_type_case = True
                        continue

                    # Otherwise, its the name of the
                    # actual object.
                    # Assign the key to be the "name"
                    # and relegate the previous name
                    # to the "parent".
                    else:
                        parent = name
                        name = key
                        continue

                # If it's giving the type of the object
                # then store that under the parent (meta)
                # object along with its indentation level.
                if key == "type":
                    assert value is not None
                    if value != "object":
                        current[parent][name] = value
                        indents[parent][name] = indent[1]
                    continue
                elif key in ["plain_text", "enum"]:
                    assert value is not None
                    if name in extras[parent].keys():
                        extras[parent][name][key] = value
                        indents[parent][name] = indent[1]
                    else:
                        extras[parent][name] = {key: value}
                        indents[parent][name] = indent[1]

            if indent[1] < indent[0]:
                # We're just adding another value

                # Here we account for the case where
                # the parent case has multiple indentation
                # levels.
                if isinstance(indents[parent][name], list):
                    parent_indentation = indents[parent][name][-1]
                else:
                    parent_indentation = indents[parent][name]

                if indent[1] == parent_indentation:
                    if value is None:
                        name = key
                        continue
                elif indent[1] < parent_indentation:
                    if value is None:
                        name = key
                        continue

        return current, specials, extras


def _find_meta_entry(entries, name):
    """Recursively find a MetaEntry with the given name in a list of entries."""
    for entry in entries:
        if isinstance(entry, yamldoc.entries.MetaEntry):
            if entry.name == name:
                return entry
            result = _find_meta_entry(entry.entries, name)
            if result is not None:
                return result
    return None


def add_type_metadata(schema, yaml, debug=False):
    """
    Modified a list of yaml entries in place to add type information
    from a parsed schema.

    Arguments:
        schema: List of schema representations from parse_schema.
        yaml: List of yaml representations from parse_yaml.
        debug: Print debug information

    Returns:
        Nothing.
    """
    for name, variables in schema.items():
        if name == "base":
            for var, var_type in variables.items():
                for value in yaml:
                    if not value.isBase:
                        if var == value.key:
                            value.type = var_type
        else:
            # Search the full YAML tree for a MetaEntry with this name
            meta_entry = _find_meta_entry(yaml, name)
            if meta_entry is None:
                continue
            for var, var_type in variables.items():
                for entry in meta_entry.entries:
                    entry_key = entry.name if isinstance(entry, yamldoc.entries.MetaEntry) else entry.key
                    if var == entry_key:
                        if debug:
                            print(f"Setting type of {var}")
                        entry.type = var_type
                        meta_entry.has_schema = True
                        entry.has_schema = True


def strip_footer(md: str) -> str:
    """Removes the attribution footer from generated markdown.

    Necessary for testing. Example footer as follows:

    ```md
    ---
    Generated by [yamldoc](https://github.com/chris1221/yaml.doc) v0.1.6
    ```

    Args:
        md (str): Markdown string with footer.

    Returns:
        str: Markdown string without footer.
    """
    if md.count("---") == 0:
        return md

    stripped_string = md[: md.rfind("---")]
    footer = md[md.rfind("---") :]

    assert stripped_string.count("---") == md.count("---") - 1
    assert len(footer) > 0
    assert footer.count("---") == 1
    assert footer.count("Generated by") == 1
    assert footer.count("yamldoc") == 1
    assert len(footer) < 100, "Footer is too long."
    assert len(footer) > 50, "Footer is too short."
    assert len(stripped_string) > 0

    return stripped_string


def add_extra_metadata(extras, yaml, debug=False):
    """
    Modified a list of yaml entries in place to add extra type information
    from a parsed schema.

    Arguments:
        schema: List of schema representations from parse_schema.
        yaml: List of yaml representations from parse_yaml.
        debug: Print debug information

    Returns:
        Nothing.
    """
    # Loop over each value of the schema
    for name, variables in extras.items():
        # Find the corresponding entry in the YAML.

        # Special case: if the name is base in the schema
        # these are top level variables
        # which need to be dealt with seperately.
        if name == "base":
            # Look for top level entries
            for var, meta in variables.items():
                for value in yaml:
                    if not value.isBase:
                        if var == value.key:
                            for key, v in meta.items():
                                value.key = value
        else:
            for value in yaml:
                if value.isBase:
                    if name == value.name:
                        for var, meta in variables.items():
                            for entry in value.entries:
                                if var == entry.key:
                                    if debug:
                                        print(f"Setting type of {var}")
                                    for key, v in meta.items():
                                        setattr(entry, key, v)


def main(
    yaml_path,
    char="#'",
    debug=False,
    schema_path=None,
    exclude_char="#'!",
    override_exclude = False,
    title="Configuration Parameters Reference",
    description="Any information about this page goes here.",
    footer=True,
):
    """
    Takes a given YAML file and optionally an associated schema, parsing each for their
    key value pairings and reports the results as a markdown document.

    Arguments:
        yaml_path: Path to YAML file.
        schema_path: Path to schema file.
        char: Special character to identify comments to be included in YAMLDOC
              documentation.
        debug: Print debug information
        title: Title of markdown generated.
        description: Description given below the title in markdown.
        footer: Whether to include the footer (generated by yamldoc + date).

    Returns:
        Nothing, prints to stdout.
    """
    # If a schema has been specified, add the
    # type information to the rest of the
    # variables.
    if schema_path is not None:
        schema, specials, extras = parse_schema(schema_path, debug)
        yaml = parse_yaml(yaml_path, char, debug, exclude_char, override_exclude)

        # Edit the yaml in place with type information.
        add_type_metadata(schema, yaml, debug)

        if "_yamldoc_title" in specials:
            title = specials["_yamldoc_title"]

        if "_yamldoc_description" in specials:
            description = specials["_yamldoc_description"]

        # And do the printing
        print("# " + title + "\n\n" + description + "\n")

        # Build the table with top level yaml

        # We only need to print this if there's no
        # top level variable first
        if not yaml[0].isBase:
            print("| Key | Value | Type | Information |")
            print("| :-: | :-: | :-: | :-- |")

        has_flat = any(not v.isBase for v in yaml)
        for value in yaml:
            if not value.isBase:
                print(value.to_markdown(schema=True))

        if has_flat and any(v.isBase for v in yaml):
            print()

        for value in yaml:
            if value.isBase:
                print(value.to_markdown(schema=True))

        if footer:
            print(
                "---\nGenerated by [yamldoc](https://github.com/chris1221/yaml.doc)"
                f" v{yamldoc.__version__} on {date.today()}"
            )

    else:
        print("# " + title + "\n\n" + description + "\n")

        yaml = parse_yaml(yaml_path, char, debug, exclude_char, override_exclude)
        # Build the table with top level yaml

        # We only need to print this if there's no
        # top level variable first
        if not yaml[0].isBase:
            print("| Key | Value | Information |")
            print("| :-: | :-: | :-- |")

        has_flat = any(not v.isBase for v in yaml)
        for value in yaml:
            if not value.isBase:
                print(value.to_markdown())

        if has_flat and any(v.isBase for v in yaml):
            print()

        for value in yaml:
            if value.isBase:
                print(value.to_markdown())

        if footer:
            print(
                "---\nGenerated by [yamldoc](https://github.com/chris1221/yaml.doc)"
                f" v{yamldoc.__version__} on {date.today()}"
            )
