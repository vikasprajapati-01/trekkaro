// import { Trek } from "@/lib/types";

// export default function TrekCard({ trek }: { trek: Trek }) {
//   return (
//     <div className="border rounded-lg p-4 shadow-sm hover:shadow-md transition">
//       <h3 className="text-lg font-semibold">{trek.name}</h3>
//       <p className="text-sm text-gray-600">{trek.region} · {trek.difficulty}</p>
//       <p className="text-sm mt-2">{trek.duration_days} days · {trek.altitude}m</p>
//       <p className="text-sm mt-2">{trek.description}</p>
//     </div>
//   );
// }

import Link from "next/link";
import { Trek } from "@/lib/types";

export default function TrekCard({ trek }: { trek: Trek }) {
  return (
    <div className="border rounded-lg p-4 shadow-sm hover:shadow-md transition flex flex-col">
      <h3 className="text-lg font-semibold">{trek.name}</h3>
      <p className="text-sm text-gray-600">{trek.region} · {trek.difficulty}</p>
      <p className="text-sm mt-2">{trek.duration_days} days · {trek.altitude}m</p>
      <Link
        href={`/treks/${trek.id}`}
        className="mt-4 inline-block text-center text-sm font-medium bg-gray-900 text-white rounded-md px-4 py-2 hover:bg-gray-700 transition"
      >
        View Details
      </Link>
    </div>
  );
}