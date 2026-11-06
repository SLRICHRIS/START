using Microsoft.AnalysisServices.Tabular;
using System.Text.Json;

if (args.Length != 1) throw new ArgumentException("Pass the SemanticModel/definition directory");
var db = TmdlSerializer.DeserializeDatabaseFromFolder(Path.GetFullPath(args[0]));
var model = db.Model;
var contractPath = Path.GetFullPath(Path.Combine(args[0], "..", "..", "model-contract.json"));
using var contract = JsonDocument.Parse(File.ReadAllText(contractPath));
var expectedTables = contract.RootElement.GetProperty("tables");
if (!model.Tables.Select(t => t.Name).ToHashSet().SetEquals(expectedTables.EnumerateObject().Select(t => t.Name)))
    throw new Exception("Reporting tables differ from model-contract.json");
var measures = model.Tables.Sum(t => t.Measures.Count);
var expectedMeasures = contract.RootElement.GetProperty("measures").EnumerateArray().Select(m => m.GetString()!);
if (!model.Tables.SelectMany(t => t.Measures).Select(m => m.Name).ToHashSet().SetEquals(expectedMeasures))
    throw new Exception("Explicit measures differ from model-contract.json");
foreach (var table in model.Tables)
{
    var expectedColumns = expectedTables.GetProperty(table.Name).EnumerateArray().Select(c => c.GetString()!);
    if (!table.Columns.Select(c => c.Name).ToHashSet().SetEquals(expectedColumns))
        throw new Exception($"{table.Name}: columns differ from model-contract.json");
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

