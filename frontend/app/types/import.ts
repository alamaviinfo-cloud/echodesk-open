// What the spreadsheet imports share (backend api/table_import). Each module's own preview, rows and counts stay in
// its types file and extend these.

/** One sheet column: its header, the field it fills (null = not taken) and whether the server guessed it. */
export interface ImportMappedColumn<Field extends string = string> {
  index: number;
  header: string;
  field: Field | null;
  auto: boolean;
}

export interface ImportColumn extends ImportMappedColumn {
  samples: string[];
  /** Sensitive column: samples withheld from this viewer. */
  samples_hidden: boolean;
}

export interface ImportFieldInfo {
  key: string;
  required: boolean;
  sensitive: boolean;
}

export interface ImportIssue {
  field: string;
  code: string;
}

/** The part every preview answer has; `Field` = the module's own field description. */
export interface ImportPreviewBase<Field = ImportFieldInfo> {
  file_name: string;
  columns: ImportColumn[];
  fields: Field[];
  missing_required: string[];
}
