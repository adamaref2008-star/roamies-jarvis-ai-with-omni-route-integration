package dev.skyforge.ai.heart;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.skyforge.ai.forge.CoreSpec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.gear.Gear;
import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.power.CoreItem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;

/**
 * Which suits a heart can reach. A heart runs a suit when it is the very core that suit was built round, or when it is
 * at least as strong as the suit needs. It can be the one in the heart slot or one that is carried.
 */
public final class Hearts {
   private Hearts() {
   }

   /** What a suit asks of a heart. */
   record Lock(int tier, String core) {
      static Lock of(ParkedSuit s) {
         ItemStack chest = s.getItemBySlot(EquipmentSlot.CHEST);
         return new Lock(s.suit() == null ? 0 : s.suit().coreTier(), chest.getOrDefault(Forge.CORE_ID.get(), ""));
      }
   }

   private static int tier(ItemStack s) {
      if (s.getItem() instanceof CoreItem c) {
         return c.tier;
      }
      if (s.getItem() instanceof NovaSeedItem) {
         return NovaSeedItem.contents(s).stream().mapToInt(SuitHelper::core).max().orElse(3);
      }
      return 0;
   }

   private static String id(ItemStack s) {
      if (s.has(Forge.CORE_ID.get())) {
         return s.get(Forge.CORE_ID.get());
      }
      return s.getItem() instanceof NovaSeedItem ? NovaSeedItem.contents(s).stream().filter(k -> k.has(Forge.CORE_ID.get())).map(k -> k.get(Forge.CORE_ID.get())).findFirst().orElse("") : "";
   }

   /** The heart that answers this lock: its own core first, then the one worn, then a carried one. Empty if there is none. */
   private static ItemStack match(ServerPlayer p, Lock lock) {
      List<ItemStack> have = new ArrayList<>();
      have.add(Heart.get(p));
      for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
         if (tier(p.getInventory().getItem(i)) > 0) {
            have.add(p.getInventory().getItem(i));
         }
      }
      if (!lock.core.isEmpty()) {
         for (ItemStack s : have) {
            if (lock.core.equals(id(s))) {
               return s;
            }
         }
      }
      return have.stream().filter(s -> tier(s) > 0 && tier(s) >= lock.tier).findFirst().orElse(ItemStack.EMPTY);
   }

   private static String wants(Lock lock) {
      CoreSpec c = lock.core.isEmpty() ? null : Forge.cores().get(lock.core);
      return "Needs " + (c != null ? "the " + c.name + " or " : "") + "a tier " + lock.tier + " core";
   }

   /** Says why this suit can't be linked to, or null when it can. */
   static String refuses(ServerPlayer p, ParkedSuit s) {
      if (Heart.get(p).isEmpty()) {
         return "Needs a core in your heart slot";
      }
      String no = Remote.refuses(s);
      return no != null ? no : match(p, Lock.of(s)).isEmpty() ? wants(Lock.of(s)) : null;
   }

   /** list, fly:id, auto:id, stay (come home and leave the suit fighting), home, or a suit's name. */
   public static String asked(ServerPlayer p, String what) {
      String op = what.contains(":") ? what.substring(0, what.indexOf(':')) : what, rest = what.substring(Math.min(what.length(), op.length() + 1)).strip();
      if (op.equals("list")) {
         list(p);
         return "";
      }
      if (op.equals("home") || op.equals("stay")) {
         if (!Remote.on(p)) {
            return "You are not flying a suit from afar.";
         }
         ParkedSuit s = Remote.end(p, op.equals("stay") ? "Back home. The suit fights on by itself" : "Back home. The suit waits where you left it");
         if (op.equals("stay") && s != null) {
            Sentry.start(s);
         }
         return "";
      }
      if (Remote.on(p)) {
         return "Come back from the suit you are flying first.";
      }
      boolean auto = op.equals("auto");
      if (!auto && !op.equals("fly")) {
         return "I don't know that.";
      }
      UUID id = null;
      try {
         id = UUID.fromString(rest);
      } catch (IllegalArgumentException e) {
         String said = rest.toLowerCase(Locale.ROOT);
         for (ParkedSuit s : standing(p)) {
            id = id == null && s.getName().getString().toLowerCase(Locale.ROOT).contains(said) ? s.getUUID() : id;
         }
         for (Calls.Spot s : Calls.spots(p)) {
            id = id == null && s.name().toLowerCase(Locale.ROOT).contains(said) ? s.suit() : id;
         }
      }
      if (id == null) {
         return rest.isEmpty() ? "No suit is standing anywhere. Hold R to step out of one and it waits for you." : "No suit called " + rest + " is standing anywhere.";
      }
      for (ParkedSuit s : standing(p)) {
         if (s.getUUID().equals(id)) {
            return auto ? auto(p, s) : Calls.remote(p, s);
         }
      }
      for (Calls.Spot s : Calls.spots(p)) {
         if (s.suit().equals(id)) {
            return auto ? "It is too far away for that. Link to it first, then leave it on autopilot." : Calls.remote(p, s);
         }
      }
      return "That suit isn't standing there any more.";
   }

   private static String auto(ServerPlayer p, ParkedSuit s) {
      String name = s.getName().getString();
      if (Sentry.on(s)) {
         Sentry.stop(s);
         return name + " goes back to its spot.";
      }
      String no = refuses(p, s);
      if (no != null) {
         return name + ": " + no;
      }
      if (s.busy) {
         return name + " is busy.";
      }
      Sentry.start(s);
      return name + " keeps watch there by itself.";
   }

   /** Their suits that are awake, in every world. */
   private static List<ParkedSuit> standing(ServerPlayer p) {
      List<ParkedSuit> out = new ArrayList<>();
      for (ServerLevel level : p.server.getAllLevels()) {
         out.addAll(level.getEntities(Gear.PARKED.get(), s -> p.getUUID().equals(s.owner()) && s.ghost == 0 && s.suit() != null));
      }
      return out;
   }

   private static void list(ServerPlayer p) {
      ItemStack heart = Heart.get(p);
      JsonObject o = new JsonObject();
      o.addProperty("t", "remotes");
      o.addProperty("heart", heart.isEmpty() ? "" : heart.getHoverName().getString());
      o.addProperty("flying", Remote.on(p) ? SuitHelper.active(p) == null ? "a suit" : SuitHelper.active(p).displayName : "");
      JsonArray all = new JsonArray();
      List<UUID> seen = new ArrayList<>();
      for (ParkedSuit s : standing(p)) {
         seen.add(s.getUUID());
         Suit suit = s.suit();
         String no = refuses(p, s);
         JsonObject k = row(p, s.getUUID(), suit.displayName, (ServerLevel)s.level(), s.blockPosition(), no != null ? no : s.busy && !Party.flying(s) ? "Busy" : "", Lock.of(s));
         k.addProperty("auto", Sentry.on(s));
         k.addProperty("awake", true);
         k.addProperty("nano", suit.nano());
         k.addProperty("kind", suit.ordinal());
         all.add(k);
      }
      for (Calls.Spot s : Calls.spots(p)) {
         ServerLevel level = p.server.getLevel(ResourceKey.create(Registries.DIMENSION, s.level()));
         if (level == null || seen.contains(s.suit())) {
            continue;
         }
         Lock lock = new Lock(s.tier(), s.core());
         all.add(row(p, s.suit(), s.name().isEmpty() ? "A suit far away" : s.name(), level, s.at(), heart.isEmpty() ? "Put a core in your heart slot first" : match(p, lock).isEmpty() ? wants(lock) : "", lock));
      }
      o.add("list", all);
      Forge.send(p, o);
   }

   private static JsonObject row(ServerPlayer p, UUID id, String name, ServerLevel level, BlockPos at, String no, Lock lock) {
      JsonObject k = new JsonObject();
      k.addProperty("id", id.toString());
      k.addProperty("name", name);
      k.addProperty("world", level.dimension().location().getPath().replace('_', ' '));
      k.addProperty("far", level == p.level() ? (int)Math.sqrt(at.distSqr(p.blockPosition())) : -1);
      k.addProperty("no", no);
      k.addProperty("with", no.isEmpty() ? match(p, lock).getHoverName().getString() : "");
      return k;
   }
}
