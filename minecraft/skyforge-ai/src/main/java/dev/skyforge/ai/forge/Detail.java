package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.world.entity.EquipmentSlot;

/** The small parts of every suit that comes with the mod. suit_detail.py works them out when the mod is built. */
public final class Detail {
   private static Map<String, List<Shape.Plate>> all;

   private Detail() {
   }

   private static List<Shape.Plate> of(String suit) {
      if (all == null) {
         all = new HashMap<>();
         try (var in = Detail.class.getResourceAsStream("/skyforge_suits/detail.json")) {
            JsonObject o = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
            for (Map.Entry<String, JsonElement> e : o.entrySet()) {
               List<Shape.Plate> list = new ArrayList<>();
               for (JsonElement k : e.getValue().getAsJsonArray()) {
                  JsonArray a = k.getAsJsonArray();
                  list.add(new Shape.Plate(a.get(0).getAsString(), a.get(1).getAsFloat(), a.get(2).getAsFloat(), a.get(3).getAsFloat(), a.get(4).getAsFloat(), a.get(5).getAsFloat(),
                     a.get(6).getAsFloat(), a.get(7).getAsString().charAt(0), a.get(8).getAsFloat(), a.get(9).getAsFloat(), a.get(10).getAsFloat(), a.get(11).getAsBoolean()));
               }
               all.put(e.getKey(), list);
            }
         } catch (Exception e) {
            org.slf4j.LoggerFactory.getLogger("skyforge").warn("No suit details", e);   // the suits are whole without them
         }
      }
      return all.getOrDefault(suit, List.of());
   }

   /** Adds a suit's details to one piece. `curve` is how round its body is, below zero for a straight one. */
   public static void dress(SuitModel m, String suit, EquipmentSlot slot, HardSurface.Lights lights, float curve) {
      ScratchModel.dress(m, slot, of(suit), lights, "fine", curve);
   }
}
