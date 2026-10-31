using Microsoft.AnalysisServices.Tabular;

if (args.Length != 1) throw new ArgumentException("Pass the SemanticModel/definition directory");
var db = TmdlSerializer.DeserializeDatabaseFromFolder(Path.GetFullPath(args[0]));
var model = db.Model;
if (model.Tables.Count != 8) throw new Exception("Expected eight reporting tables");
var measures = model.Tables.Sum(t => t.Measures.Count);
if (measures != 27) throw new Exception("Expected 27 explicit measures");
foreach (var table in model.Tables)
{
    if (table.Partitions.Count != 1 || table.Partitions[0].Mode != ModeType.DirectQuery)
        throw new Exception($"{table.Name}: expected exactly one DirectQuery partition");
    if (table.Partitions[0].Source is not MPartitionSource source || !source.Expression.Contains("PostgreSQL.Database"))
        throw new Exception($"{table.Name}: expected PostgreSQL Power Query source");
}
foreach (var rel in model.Relationships.OfType<SingleColumnRelationship>())
{
    if (rel.FromColumn is null || rel.ToColumn is null) throw new Exception("Unresolved relationship");
}
Console.WriteLine($"Microsoft TOM parsed TMDL: {model.Tables.Count} DirectQuery tables, {measures} measures, {model.Relationships.Count} relationships");

